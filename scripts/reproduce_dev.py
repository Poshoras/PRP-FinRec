"""Rebuild the frozen DEV ensemble from its nine archived prediction streams."""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prp_finrec.ensemble import patch
from prp_finrec.score import score

DATA_SHA256 = "d0d6cfe027732bab45fdcf9af80eff4fefddc789aedae9bdce0d3d6cfd05cfb6"
MANIFEST_SHA256 = "d7e15a3be461cd3a3d73489cbded9cafc93b7e2c86aeb9106d80d6bf117de67d"
FINAL_PREDICTION_SHA256 = {
    "DEV-S": "11e3833d083bfdb08373c7d13c9c2117500bec6bdb7756c50e6450ef9a6d4400",
    "DEV-M": "584c29323740a78bf6af569ce6a02fc92db7ea2792d091ee1b9b7f8ec6838e01",
}
EXPECTED = {
    "DEV-S": {"n": 100, "pref@3": 0.83, "prof@3": 0.86, "comb@3": 0.71},
    "DEV-M": {"n": 400, "pref@3": 0.7175, "prof@3": 0.8175, "comb@3": 0.5525},
}
VOTERS = (
    "sft_v1", "dpo", "universe_sft", "universe_dpo",
    "seed2026", "seed2027", "seed2028", "return_ranked",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    raw_data = ROOT / "data/FAR-Trans.zip"
    if sha256(raw_data) != DATA_SHA256:
        raise ValueError("FAR-Trans.zip does not match the official archive")
    compressed_manifest = ROOT / "harness_artifacts/manifest_dev.jsonl.gz"
    if sha256(compressed_manifest) != MANIFEST_SHA256:
        raise ValueError("Frozen development manifest changed")
    component_hashes = json.loads(
        (ROOT / "configs/component_sha256.json").read_text(encoding="utf-8")
    )
    with tempfile.TemporaryDirectory(prefix="prp-finrec-") as directory:
        temporary = Path(directory)
        with zipfile.ZipFile(raw_data) as archive:
            for member in ("FAR-Trans/asset_information.csv", "FAR-Trans/transactions.csv"):
                archive.extract(member, temporary)
        isin_csv = temporary / "FAR-Trans/asset_information.csv"
        transactions = temporary / "FAR-Trans/transactions.csv"
        manifest = temporary / "manifest_dev.jsonl"
        with gzip.open(compressed_manifest, "rb") as source:
            with manifest.open("wb") as destination:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    destination.write(block)

        for split, expected in EXPECTED.items():
            component_dir = ROOT / "components" / split
            for name, wanted in component_hashes[split].items():
                path = component_dir / f"{name}.jsonl"
                if sha256(path) != wanted:
                    raise ValueError(f"{split}/{name}: component hash differs")
            predictions = temporary / f"{split}-predictions.jsonl"
            patch_stats = patch(
                manifest,
                transactions,
                component_dir / "baseline.jsonl",
                [component_dir / f"{name}.jsonl" for name in VOTERS],
                predictions,
                split,
            )
            archived = ROOT / "results" / split
            if sha256(predictions) != FINAL_PREDICTION_SHA256[split]:
                raise AssertionError(f"{split}: rebuilt predictions have a different hash")
            if predictions.read_bytes() != (archived / "predictions.jsonl").read_bytes():
                raise AssertionError(f"{split}: rebuilt predictions differ from archive")

            output = temporary / split
            metrics = score(manifest, isin_csv, predictions, output, split)["metrics"]
            for key, wanted in expected.items():
                if metrics[key] != wanted:
                    raise AssertionError(f"{split} {key}: {metrics[key]} != {wanted}")
            for generated, saved in (
                ("summary.json", "archived_summary.json"),
                ("hits.csv", "archived_hits.csv"),
            ):
                if (output / generated).read_bytes() != (archived / saved).read_bytes():
                    raise AssertionError(f"{split}: {generated} differs from archive")
            print(json.dumps({
                "split": split,
                **{key: metrics[key] for key in expected},
                "changed_rows": patch_stats["changed_rows"],
            }, sort_keys=True))


if __name__ == "__main__":
    main()
