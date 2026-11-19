# Task 36 — Consolidated Final Experimental Results

## Dataset and analysis protocol

- **150 CodeNet problems:** 150 human and 150 AI originals (75 GPT, 75 Qwen). The 300 originals contain 50 calibration problem pairs (100 programs) and 100 held-out problem pairs (200 programs).
- **Held-out allocation:** 50 GPT-assigned and 50 Qwen-assigned problems. GPT/Qwen subgroups contain different problem sets; subgroup differences are not causal generator comparisons.
- **Three detectors:** Binoculars, Fast-DetectGPT, SemEval UniXcoder. Task25 calibrated and locked all thresholds using only calibration data; Task26–35 did not refit them.
- **Style edits:** 541 validated, changed variants across formatting, naming, and comments. Scores were matched to the same unedited original programs.
- **Normalization:** 200 normalized originals scored with all three detectors (600 scores). The 541 validated normalized edited views equal their corresponding normalized parent texts exactly. Only 185 of the 200 normalized originals were sample-behavior verified; the other 15 are excluded from the primary matched edit comparisons.
- **Uncertainty:** 2,000 problem-clustered percentile-bootstrap repetitions, 95% confidence intervals, with the 100 complete human–AI held-out pairs as clusters. Comparisons are exploratory (no multiple-testing adjustment).

## Held-out baseline performance

AUROC measures ranking quality independently of the locked classification threshold; balanced accuracy and F1 use the fixed Task25 thresholds.

| Detector | AUROC [95% CI] | Balanced accuracy [95% CI] | F1 [95% CI] |
| --- | ---: | ---: | ---: |
| Binoculars | 0.8042 [0.7486, 0.8555] | 0.7400 [0.6750, 0.8000] | 0.7524 [0.6927, 0.8091] |
| Fast-DetectGPT | 0.8061 [0.7486, 0.8603] | 0.7100 [0.6500, 0.7650] | 0.7157 [0.6533, 0.7736] |
| SemEval UniXcoder | 0.8959 [0.8589, 0.9309] | 0.8050 [0.7550, 0.8500] | 0.7937 [0.7351, 0.8469] |

SemEval has the highest point-estimate held-out AUROC. Do not claim a statistically established advantage without consulting the paired detector-difference CIs in `task34_baseline_detector_comparisons.csv`.

## Matched style-edit and normalization AUROC

Each row compares **the same complete human/AI problem pairs** for a specific edit type. The normalization delta is relative to the same matched original set, not the full 100-pair baseline.

| Detector | Edit | Pairs | Original AUROC | Edited AUROC | Normalized AUROC | Edited − original [95% CI] | Normalized − original [95% CI] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Binoculars | format | 79 | 0.8218 | 0.6667 | 0.4158 | -0.1551 [-0.1945, -0.1154] | -0.4060 [-0.4823, -0.3298] |
| Binoculars | naming | 78 | 0.8046 | 0.7041 | 0.4408 | -0.1004 [-0.1469, -0.0562] | -0.3637 [-0.4390, -0.2866] |
| Binoculars | comments | 85 | 0.8025 | 0.7521 | 0.4328 | -0.0504 [-0.0999, 0.0015] | -0.3697 [-0.4468, -0.2944] |
| Fast-DetectGPT | format | 79 | 0.7973 | 0.6626 | 0.5571 | -0.1348 [-0.1700, -0.1032] | -0.2402 [-0.3186, -0.1549] |
| Fast-DetectGPT | naming | 78 | 0.7904 | 0.6731 | 0.5901 | -0.1174 [-0.1619, -0.0758] | -0.2004 [-0.2733, -0.1228] |
| Fast-DetectGPT | comments | 85 | 0.7911 | 0.7125 | 0.5655 | -0.0786 [-0.1366, -0.0244] | -0.2256 [-0.2969, -0.1524] |
| SemEval UniXcoder | format | 79 | 0.9170 | 0.7444 | 0.5326 | -0.1726 [-0.2548, -0.0947] | -0.3844 [-0.4575, -0.3118] |
| SemEval UniXcoder | naming | 78 | 0.8910 | 0.8798 | 0.5143 | -0.0112 [-0.0201, -0.0043] | -0.3767 [-0.4532, -0.3013] |
| SemEval UniXcoder | comments | 85 | 0.8947 | 0.8615 | 0.5359 | -0.0332 [-0.0552, -0.0126] | -0.3588 [-0.4331, -0.2868] |

- **8 of 9** combined matched style-edit AUROC confidence intervals lie entirely below zero. This is exploratory, not familywise-corrected significance.
- Normalized edited scores match normalized parent scores **by construction**. This eliminates the measured style-edit effect but does not demonstrate improved original/AI discrimination. All three detectors had poorer AUROC on normalized text in these matched comparisons.
- The source of normalization-related degradation has not been established; removing useful style features, template artifacts, and other distribution shifts remain hypotheses.

## Prediction flips across the 541 validated style edits

| Detector | Flips / edits | Raw flip rate [95% CI] | Normalized edit–parent flip rate |
| --- | ---: | ---: | ---: |
| Binoculars | 114 / 541 | 21.07% [17.45%, 24.68%] | 0% by construction |
| Fast-DetectGPT | 127 / 541 | 23.48% [19.96%, 26.86%] | 0% by construction |
| SemEval UniXcoder | 99 / 541 | 18.30% [15.73%, 20.85%] | 0% by construction |

## Research interpretation

1. Style-only changes can reduce authorship-discrimination quality, as measured by matched AUROC comparisons, even when examples pass the available sample tests.
2. Normalizing code before scoring eliminated text differences between the accepted edited versions and their normalized parent programs, but severely degraded the raw-code detectors’ AUROC on the tested subsets.
3. SemEval produced highly extreme scores and shifted toward low machine-likelihood scores after normalization; these numbers are **not demonstrated calibrated probabilities**.
4. Some robustness comparisons use a selected subset of problems with verified sample behavior; full-dataset generalization and causal mechanisms are not established.

## Limitations to disclose

- Sample-based behavior checks do not establish full semantic equivalence. Fifteen normalized original programs had baseline sample failures and remain behavior-unverified, with no included primary validated edit views.
- Fourteen main Qwen generation records have incomplete settings/timestamps; five Qwen image-handling records and 12 pilot Qwen records have provenance gaps. Some image inputs were not fully archived.
- GPT pilot temperature (0.0) differs from GPT main-study temperature (0.2). GPT and Qwen are assigned different CodeNet problems.
- Identical-code, duplicate-ID and close-text cross-split checks did not detect overlap, but do not rule out semantic duplication, public CodeNet pretraining exposure, or other contamination.
- SemEval input length was capped at 512 tokens; truncation can affect scoring. Near-zero or near-one SemEval model scores are not verified as calibrated posteriors.
- The Task34 95% CIs are exploratory and do not correct for multiple comparisons. Edited views share parents, requiring clustered resampling.
- Normalization was not recalibrated on evaluation labels. It is not possible to conclude that changing score direction or thresholds would remedy the decline without a new independent protocol.
- The 75 high-priority examples in the Task35 triage CSV were flagged for possible manual review; the automated audit does not establish that source-level review occurred.

## Source tables and audit trail

- Held-out baseline metrics: `results/task26_evaluation/task26_heldout_metrics.csv`.
- Matched original and edited comparisons: `results/task31_robustness/task31_matched_auroc_balanced_accuracy.csv`.
- Normalization comparisons: `results/task33_normalization/task33_matched_robustness_comparisons.csv`.
- Statistical uncertainty: `results/task34_statistics/task34_results_summary.md` and the six corresponding CSV files.
- Unusual outcomes and accepted limitations: `results/task35_investigation/task35_results_summary.md` and `Task19_accepted_limitations_reference.md`.
- File-level SHA-256 fingerprints: `task36_sha256_manifest.csv` in the research archive.

**Study stage:** Experiment and computational analyses complete; manuscript writing and any optional illustrative manual case review are separate activities.

