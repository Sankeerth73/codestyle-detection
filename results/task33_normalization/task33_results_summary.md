# Task 33 — Style-normalization evaluation

- Detector scoring: **200 distinct normalized originals × 3 detectors = 600 verified scores**.
- Normalized functional behavior: **185/200** sample-validated; excluded/uncertain cases: **15**.
- Validated edited programs supported by normalized behavior: **541/541**.

All 541 normalized edited strings equal their normalized parent strings. Consequently their normalized scores and predictions are identical to their normalized parents **by construction**. This eliminates the perturbation in the normalized representation, but does NOT prove improved classification accuracy.

## Matched held-out AUROC results (combined generator group)

| Detector | Edit type | Pairs | Raw original | Raw edited | Normalized original = edited |
|---|---|---:|---:|---:|---:|
| Binoculars | format | 79 | 0.8218 | 0.6667 | 0.4158 |
| Fast-DetectGPT | format | 79 | 0.7973 | 0.6626 | 0.5571 |
| SemEval UniXcoder | format | 79 | 0.9170 | 0.7444 | 0.5326 |
| Binoculars | naming | 78 | 0.8046 | 0.7041 | 0.4408 |
| Fast-DetectGPT | naming | 78 | 0.7904 | 0.6731 | 0.5901 |
| SemEval UniXcoder | naming | 78 | 0.8910 | 0.8798 | 0.5143 |
| Binoculars | comments | 85 | 0.8025 | 0.7521 | 0.4328 |
| Fast-DetectGPT | comments | 85 | 0.7911 | 0.7125 | 0.5655 |
| SemEval UniXcoder | comments | 85 | 0.8947 | 0.8615 | 0.5359 |

## Interpretation and caveats

Raw scores use the original Task25 thresholds; none were refit on held-out data.
Normalization removes edited-versus-parent score differences because the canonical text is identical, but its absolute impact on balanced accuracy and AUROC must also be considered.
Failures of normalized sample execution are omitted from primary matched-pair results and documented separately.
Sample-test agreement does not prove program equivalence for arbitrary inputs.
Task34 will quantify uncertainty with resampling clustered by problem, not by individual edits.
