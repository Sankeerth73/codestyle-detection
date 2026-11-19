# Task 36 — Reproducibility and claim boundaries

## Locked evaluation protocol

Task25 locked the three detector score thresholds using only calibration programs. Task26 held-out results, Task31 matched style-edit contrasts, Task33 normalized contrasts, Task34 confidence intervals, and Task35 investigations all preserve that lock. This final step aggregates the existing reports; it performs no detector inference or statistical refitting.

## Resampling

Task34 used 2,000 stratified nonparametric percentile bootstrap repetitions with complete human/AI CodeNet problem pairs as sampling clusters, preserving associated edit dependence. See the exact source script and Task34 verification report for seed and detailed implementation.

## Primary and diagnostic comparisons

Primary normalization comparisons use only complete matched human-and-AI problem pairs whose edited and normalized views passed the recorded sample-eligibility checks. Scores across all 100 normalized problem pairs may be used as diagnostics only because 15 originals remained behavior-unverified.

## Permitted findings

- Style-only modifications reduce AUROC for most detector/edit-type combinations on the matched held-out evaluation sets.
- All 541 accepted normalized edits have identical canonicalized text to the corresponding normalized parent; zero canonical edit-induced difference is structurally guaranteed.
- After normalization, all three previously locked detectors had reduced AUROC in the matched comparisons.

## Claims that the evidence does not permit

- Normalization improves detection accuracy; it did not on these datasets.
- Normalization is the proven causal reason for a specific model feature failure.
- Available sample tests prove all-output program equivalence.
- Extreme SemEval scores are well-calibrated posterior probabilities.
- GPT is causally easier/harder to detect than Qwen; held-out problem assignments differ.
- Absence of leakage or pretraining contamination beyond the tested duplicate/similarity checks.
- Exploratory CIs excluding zero prove familywise statistical significance.

## Reproduction references

See the source result files included in the archive and `task36_sha256_manifest.csv`. The archive does not claim to contain underlying model weights or all raw image prompts. A SHA-256 digest verifies the contents of the archived file, not the scientific validity of the method.

