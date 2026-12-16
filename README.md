# PRP-FinRec

Frozen development result for FAR-Trans financial asset recommendation. This repository contains **only the 0.5525 Comb@3 method's evaluation chain**: the official raw dataset, frozen development instances, nine archived prediction streams per split, the final consensus rule, strict scorer, and checked outputs.

## Reported development result

| Split | Instances | Pref@3 | Prof@3 | Comb@3 |
|---|---:|---:|---:|---:|
| DEV-S | 100 | 0.8300 | 0.8600 | 0.7100 |
| DEV-M | 400 | 0.7175 | 0.8175 | **0.5525** |

DEV-S is nested in DEV-M. Both are development splits; **FINAL was not evaluated**. Each metric counts every instance, and a recommendation is valid only when it contains three distinct ISINs from the FAR-Trans asset universe.

## Reproduce the result

Requires Python 3.10+ and no third-party packages:

```bash
git clone https://github.com/Poshoras/PRP-FinRec.git
cd PRP-FinRec
python3 scripts/reproduce_dev.py
```

The script checks the raw-data and component hashes, rebuilds the final predictions from the nine archived streams using transactions dated before each recommendation, and rescoring both splits. It requires the rebuilt predictions, summaries, and per-instance hits to match the archived outputs byte for byte.

## Repository map

| Path | Purpose |
|---|---|
| `data/FAR-Trans.zip` | Unmodified official raw data; attribution in `data/README.md` |
| `harness_artifacts/manifest_dev.jsonl.gz` | Frozen 400-row DEV manifest, including DEV-S |
| `components/DEV-S/`, `components/DEV-M/` | Baseline plus eight component prediction streams |
| `prp_finrec/ensemble.py` | Final repeated-buy consensus rule |
| `prp_finrec/score.py` | Strict Hit@3 evaluator |
| `configs/` | Component hashes, reported scores, historical environment |
| `results/` | Frozen final predictions, summaries, and per-instance hits |
| `scripts/reproduce_dev.py` | One-command reconstruction and verification |

Read [METHOD.md](METHOD.md) for the exact aggregation rule and [REPRODUCIBILITY.md](REPRODUCIBILITY.md) for what this result does and does not establish.

## Model weights and scope

The command reproduces **the 0.5525 result from archived model predictions**. It does not retrain the models or establish that fresh model inference yields identical predictions: four auxiliary adapters' original weights were pruned, and one remains unretrained. The repository contains no usable end-to-end checkpoint set. This boundary is documented in [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

## Attribution and licenses

FAR-Trans: Javier Sanz-Cruzado Puig, Nikolaos Droukas, and Richard McCreadie (2024), DOI [10.5525/gla.researchdata.1658](https://doi.org/10.5525/gla.researchdata.1658), CC BY 4.0. The dataset remains under its original license. This research builds on the idea of [FLARKO](https://github.com/brains-group/FLARKO). Project code is under [MIT](LICENSE).
