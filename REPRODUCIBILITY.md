# Reproducibility boundary

## Verified: final method and development score

`python3 scripts/reproduce_dev.py` rebuilds the final DEV-S and DEV-M predictions from the archived baseline and eight voter streams. It reads the official FAR-Trans transactions and uses only transactions with `timestamp < instance date` for the final repeated-buy consensus patch. It then runs the frozen strict Hit@3 scorer.

The script checks SHA-256 of the official data ZIP, all 18 component streams, and both final prediction files. It also byte-compares rebuilt final predictions, scoring summaries, and per-instance hit tables with the archived files. Observed scores are DEV-S Comb@3 **0.7100** (`n=100`) and DEV-M Comb@3 **0.5525** (`n=400`). DEV-S is included in DEV-M. FINAL was not scored.

This check reconstructs the **aggregation and score**. It does not independently revalidate how the archived model prediction streams were originally generated.

## Not verified: fresh model inference

The 0.5525 ensemble uses eight model streams. Three primary adapter weight archives were retained in the historical S3 research area. Four auxiliary adapters' original weights were pruned. Three compact seed adapters were retrained, but their DEV-S recommendations differ from the archived streams on 27, 25, and 27 rows. The return-ranked adapter's original weights are still missing. Therefore a new end-to-end run from model weights cannot currently be claimed to reproduce 0.5525.

Historical GPU package versions are recorded in `configs/training_environment.txt` for provenance, not as a tested installation recipe. The public repository intentionally has no large model checkpoints or training-run detritus.
