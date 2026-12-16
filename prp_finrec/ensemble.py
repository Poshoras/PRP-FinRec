"""Patch frozen predictions with repeated-buy, multi-model consensus candidates."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from typing import Any


def _load_predictions(path: Path) -> dict[str, dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        return {
            str(row["instance_id"]): row
            for row in map(json.loads, handle)
            if row
        }


def _load_buy_counts(
    transactions_path: Path,
    rows: list[dict[str, Any]],
) -> dict[str, Counter[str]]:
    customer_ids = {
        str(row["customer_id"])
        for row in rows
        if row.get("customer_id")
    }
    transactions: dict[str, list[dict[str, str]]] = defaultdict(list)
    with transactions_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["customerID"] in customer_ids:
                transactions[row["customerID"]].append(row)

    counts: dict[str, Counter[str]] = {}
    for row in rows:
        instance_id = str(row["instance_id"])
        customer_id = str(row.get("customer_id") or "")
        cutoff = str(row["date"])
        counts[instance_id] = Counter(
            item["ISIN"]
            for item in transactions.get(customer_id, [])
            if item["timestamp"] < cutoff
            and item["transactionType"] == "Buy"
        )
    return counts


def _qualifies(total_votes: int, first_votes: int, buys: int) -> bool:
    """Apply the two frozen, label-free support tiers."""
    return (total_votes >= 6 and buys >= 3) or (
        first_votes >= 2 and total_votes >= 4 and buys >= 2
    )


def patch(
    manifest_path: Path,
    transactions_path: Path,
    baseline_path: Path,
    model_paths: list[Path],
    output_path: Path,
    split: str,
) -> dict[str, int]:
    split_field = {"DEV-S": "dev_s", "DEV-M": "dev_m"}[split]
    with manifest_path.open(encoding="utf-8") as handle:
        rows = [
            row
            for row in map(json.loads, handle)
            if row.get(split_field)
        ]
    instance_ids = {str(row["instance_id"]) for row in rows}
    baseline = _load_predictions(baseline_path)
    models = [_load_predictions(path) for path in model_paths]
    for values in [baseline, *models]:
        if values.keys() != instance_ids:
            raise ValueError("Prediction IDs must match selected manifest IDs")

    buy_counts = _load_buy_counts(transactions_path, rows)
    changed_rows = changed_slots = 0
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as sink:
        for row in rows:
            instance_id = str(row["instance_id"])
            total_votes: Counter[str] = Counter()
            first_votes: Counter[str] = Counter()
            for model in models:
                recommendations = list(
                    model[instance_id].get("recommendations") or []
                )[:3]
                for position, isin in enumerate(recommendations):
                    total_votes[isin] += 1
                    if position == 0:
                        first_votes[isin] += 1

            buys = buy_counts[instance_id]
            selected = list(
                baseline[instance_id].get("recommendations") or []
            )[:3]
            original = list(selected)
            challengers = sorted(
                (
                    isin
                    for isin in total_votes
                    if isin not in selected
                    and _qualifies(
                        total_votes[isin],
                        first_votes[isin],
                        buys[isin],
                    )
                ),
                key=lambda isin: (
                    -total_votes[isin],
                    -first_votes[isin],
                    -buys[isin],
                    isin,
                ),
            )
            for challenger in challengers[:3]:
                weakest_index = min(
                    range(len(selected)),
                    key=lambda index: (
                        total_votes[selected[index]],
                        first_votes[selected[index]],
                        buys[selected[index]],
                        index,
                    ),
                )
                selected[weakest_index] = challenger
                changed_slots += 1
            changed_rows += selected != original
            sink.write(
                json.dumps(
                    {
                        "instance_id": instance_id,
                        "recommendations": selected,
                        "elapsed_seconds": baseline[instance_id].get(
                            "elapsed_seconds"
                        ),
                        "error": baseline[instance_id].get("error"),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    return {
        "split": split,
        "n": len(rows),
        "models": len(models),
        "changed_rows": changed_rows,
        "changed_slots": changed_slots,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--transactions", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--models", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--split", choices=("DEV-S", "DEV-M"), required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            patch(
                args.manifest,
                args.transactions,
                args.baseline,
                args.models,
                args.output,
                args.split,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
