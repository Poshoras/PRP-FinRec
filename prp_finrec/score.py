"""Strict Hit@3 scoring. The evaluator never drops an instance."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any


def legal_isins(csv_path: Path) -> set[str]:
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        return {row["ISIN"].strip() for row in csv.DictReader(handle) if row["ISIN"].strip()}


def validate_recommendations(value: Any, universe: set[str]) -> bool:
    return (
        isinstance(value, list) and len(value) == 3
        and all(isinstance(x, str) and x in universe for x in value)
        and len(set(value)) == 3
    )


def _timing_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    values = []
    for item in items:
        value = item.get("elapsed_seconds")
        if (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            and value >= 0
        ):
            values.append(float(value))
    if not values:
        return {
            "timed_instances": 0,
            "total_seconds": None,
            "mean_seconds": None,
            "p50_seconds": None,
            "p95_seconds": None,
            "max_seconds": None,
        }
    values.sort()

    def quantile(q: float) -> float:
        position = (len(values) - 1) * q
        lower = math.floor(position)
        upper = math.ceil(position)
        if lower == upper:
            return values[lower]
        fraction = position - lower
        return values[lower] * (1 - fraction) + values[upper] * fraction

    return {
        "timed_instances": len(values),
        "total_seconds": sum(values),
        "mean_seconds": sum(values) / len(values),
        "p50_seconds": quantile(0.50),
        "p95_seconds": quantile(0.95),
        "max_seconds": values[-1],
    }


def _summary(hits: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(hits)
    valid = sum(row["valid"] for row in hits)
    result: dict[str, Any] = {"n": n, "valid": valid, "valid_rate": valid / n if n else 0.0}
    for key in ("pref", "prof", "comb"):
        p = sum(row[key] for row in hits) / n if n else 0.0
        result[f"{key}@3"] = p
        result[f"{key}_se"] = math.sqrt(p * (1 - p) / n) if n else 0.0
    result["invalid_or_missing"] = n - valid
    result["reported_errors"] = sum(bool(item.get("error")) for item in predictions)
    result["timing"] = _timing_summary(predictions)
    return result


def score(manifest: Path, isin_csv: Path, predictions: Path, output: Path,
          split: str, allow_final: bool = False) -> dict[str, Any]:
    if split == "FINAL" and not allow_final:
        raise ValueError("FINAL is locked; pass --allow-final only after owner authorization")
    split_field = {"DEV-S": "dev_s", "DEV-M": "dev_m", "FINAL": "final"}[split]
    output.mkdir(parents=True, exist_ok=True)
    universe = legal_isins(isin_csv)
    pred: dict[str, dict[str, Any]] = {}
    with predictions.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            item = json.loads(line)
            instance_id = item["instance_id"]
            if instance_id in pred:
                raise ValueError(f"Duplicate prediction: {instance_id}")
            pred[instance_id] = {
                "recommendations": item.get("recommendations"),
                "elapsed_seconds": item.get("elapsed_seconds"),
                "error": item.get("error"),
            }
    hits: list[dict[str, Any]] = []
    selected_predictions: list[dict[str, Any]] = []
    with manifest.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if not row[split_field]:
                continue
            item = pred.pop(row["instance_id"], None)
            recommendations = item.get("recommendations") if item is not None else None
            valid = validate_recommendations(recommendations, universe)
            top3 = set(recommendations) if valid else set()
            selected_predictions.append(item if item is not None else {})
            hit = {
                "instance_id": row["instance_id"], "date": row["date"],
                "final": row["final"], "dev_m": row["dev_m"], "dev_s": row["dev_s"],
                "valid": valid,
            }
            for key in ("pref", "prof", "comb"):
                hit[key] = int(bool(top3.intersection(row["targets"][key])))
            hits.append(hit)
    if pred:
        raise ValueError(f"{len(pred)} predictions have unknown instance IDs")
    with (output / "hits.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(hits[0]) if hits else ["instance_id"])
        writer.writeheader()
        writer.writerows(hits)
    report = {"split": split, "metrics": _summary(hits, selected_predictions)}
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def paired_delta(candidate_hits: Path, reference_hits: Path, metric: str = "comb") -> dict[str, float | int]:
    if metric not in {"pref", "prof", "comb"}:
        raise ValueError(metric)
    def read(path: Path) -> dict[str, int]:
        with path.open(newline="", encoding="utf-8") as handle:
            return {row["instance_id"]: int(row[metric]) for row in csv.DictReader(handle)}
    candidate, reference = read(candidate_hits), read(reference_hits)
    if candidate.keys() != reference.keys():
        raise ValueError("Paired hits must contain identical instance IDs")
    diffs = [candidate[k] - reference[k] for k in sorted(candidate)]
    n = len(diffs)
    mean = sum(diffs) / n if n else 0.0
    variance = sum((d - mean) ** 2 for d in diffs) / (n - 1) if n > 1 else 0.0
    return {"n": n, "delta": mean, "se": math.sqrt(variance / n) if n else 0.0}
