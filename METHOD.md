# The frozen 0.5525 method

The task takes a `(customer_id, date)` instance and outputs three ordered, distinct ISINs. `Pref@3` tests a hit against assets bought in the following 180 days; `Prof@3` tests a hit against assets that rose in that period; `Comb@3` tests a hit against their intersection. Each instance contributes to the denominator even if its prediction is missing or invalid.

## Inputs

For each split, `components/<split>/` contains an archived baseline prediction and eight voter streams in this fixed order:

1. `sft_v1.jsonl`: compact candidate SFT;
2. `dpo.jsonl`: hard-negative DPO;
3. `universe_sft.jsonl`: universe-aware SFT;
4. `universe_dpo.jsonl`: universe-aware DPO;
5. `seed2026.jsonl`, `seed2027.jsonl`, `seed2028.jsonl`: three compact SFT seeds;
6. `return_ranked.jsonl`: return-ranked SFT.

`baseline.jsonl` is the archived legal-completed ensemble that the final rule patches. These are **prediction streams**, not model weights. Their SHA-256 values are fixed in `configs/component_sha256.json`.

## Final consensus rule

`prp_finrec/ensemble.py` is the original frozen implementation. For each instance it:

1. Counts each asset's appearances in the eight voters' top three (`total_votes`) and at rank one (`first_votes`).
2. Counts that customer's `Buy` transactions with `timestamp < date` for each asset. This is the only raw transaction feature used by the patch.
3. Considers a challenger outside the baseline top three when it has either at least six total votes and three prior buys, or at least two first-place votes, four total votes, and two prior buys.
4. Orders challengers by total votes, first-place votes, prior buys, then ISIN. Up to three challengers replace the weakest current slots according to the inverse vote and buy ordering.

The frozen patch changes 9 of 100 DEV-S rows and 32 of 400 DEV-M rows. The one-command script verifies that its output matches the archived final prediction files exactly, then scores them with the frozen strict evaluator.

## Evaluation boundary

The public manifest contains only DEV-M's 400 instances, including the nested 100 DEV-S instances. FINAL labels and predictions are excluded. The component generation and original model training cannot be rerun exactly from this package; see `REPRODUCIBILITY.md`.
