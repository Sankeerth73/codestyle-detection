# Task 34 — Bootstrap uncertainty and statistical comparisons

- **2,000** bootstrap replicates, RNG seed **6983**; 95% percentile intervals.
- Resampling unit: **CodeNet problem ID** (entire human/AI pair, with all dependent edits). Combined analyses preserve GPT/Qwen proportions.
- No held-out threshold fitting; Task25 thresholds are unchanged. All analyses use held-out evaluation problems only.

## Held-out baseline uncertainty

| Detector | Group | n pairs | AUROC [95% CI] | Balanced accuracy [95% CI] | F1 [95% CI] |
|---|---|---:|---|---|---|
| Binoculars | Combined | 100 | 0.8042 [0.7486, 0.8555] | 0.7400 [0.6750, 0.8000] | 0.7524 [0.6927, 0.8091] |
| Fast-DetectGPT | Combined | 100 | 0.8061 [0.7486, 0.8603] | 0.7100 [0.6500, 0.7650] | 0.7157 [0.6533, 0.7736] |
| SemEval UniXcoder | Combined | 100 | 0.8959 [0.8589, 0.9309] | 0.8050 [0.7550, 0.8500] | 0.7937 [0.7351, 0.8469] |
| Binoculars | GPT | 50 | 0.8596 [0.7940, 0.9236] | 0.8000 [0.7300, 0.8700] | 0.8077 [0.7358, 0.8762] |
| Fast-DetectGPT | GPT | 50 | 0.8600 [0.7868, 0.9236] | 0.7900 [0.7200, 0.8502] | 0.8000 [0.7308, 0.8598] |
| SemEval UniXcoder | GPT | 50 | 0.9264 [0.8812, 0.9684] | 0.8300 [0.7600, 0.8900] | 0.8247 [0.7527, 0.8889] |
| Binoculars | Qwen | 50 | 0.7488 [0.6608, 0.8360] | 0.6800 [0.5800, 0.7800] | 0.6981 [0.6042, 0.7925] |
| Fast-DetectGPT | Qwen | 50 | 0.7424 [0.6472, 0.8320] | 0.6300 [0.5300, 0.7200] | 0.6263 [0.5149, 0.7239] |
| SemEval UniXcoder | Qwen | 50 | 0.8652 [0.8044, 0.9228] | 0.7800 [0.7100, 0.8500] | 0.7609 [0.6667, 0.8421] |

## Matched style-edit AUROC changes (combined group)

| Detector | Edit type | n matched pairs | AUROC delta, edited − original [95% CI] |
|---|---|---:|---|
| Binoculars | format | 79 | -0.1551 [-0.1945, -0.1154] |
| Fast-DetectGPT | format | 79 | -0.1348 [-0.1700, -0.1032] |
| SemEval UniXcoder | format | 79 | -0.1726 [-0.2548, -0.0947] |
| Binoculars | naming | 78 | -0.1004 [-0.1469, -0.0562] |
| Fast-DetectGPT | naming | 78 | -0.1174 [-0.1619, -0.0758] |
| SemEval UniXcoder | naming | 78 | -0.0112 [-0.0201, -0.0043] |
| Binoculars | comments | 85 | -0.0504 [-0.0999, 0.0015] |
| Fast-DetectGPT | comments | 85 | -0.0786 [-0.1366, -0.0244] |
| SemEval UniXcoder | comments | 85 | -0.0332 [-0.0552, -0.0126] |

## Normalization AUROC changes (combined group)

| Detector | Edit type | n pairs | Normalized − raw original AUROC [95% CI] | Normalized − raw edited AUROC [95% CI] |
|---|---|---:|---|---|
| Binoculars | format | 79 | -0.4060 [-0.4823, -0.3298] | -0.2509 [-0.3238, -0.1796] |
| Fast-DetectGPT | format | 79 | -0.2402 [-0.3186, -0.1549] | -0.1054 [-0.1843, -0.0194] |
| SemEval UniXcoder | format | 79 | -0.3844 [-0.4575, -0.3118] | -0.2118 [-0.2846, -0.1426] |
| Binoculars | naming | 78 | -0.3637 [-0.4390, -0.2866] | -0.2633 [-0.3333, -0.1961] |
| Fast-DetectGPT | naming | 78 | -0.2004 [-0.2733, -0.1228] | -0.0830 [-0.1642, 0.0013] |
| SemEval UniXcoder | naming | 78 | -0.3767 [-0.4532, -0.3013] | -0.3655 [-0.4436, -0.2896] |
| Binoculars | comments | 85 | -0.3697 [-0.4468, -0.2944] | -0.3193 [-0.4068, -0.2339] |
| Fast-DetectGPT | comments | 85 | -0.2256 [-0.2969, -0.1524] | -0.1470 [-0.2223, -0.0671] |
| SemEval UniXcoder | comments | 85 | -0.3588 [-0.4331, -0.2868] | -0.3255 [-0.4010, -0.2509] |

## All-edits prediction-flip rates (clustered CI)

| Detector | Edits | Raw flip rate [95% CI] | Normalized parent-to-edit flip rate |
|---|---:|---|---:|
| Binoculars | 541 | 21.07% [17.45%, 24.68%] | 0% by construction |
| Fast-DetectGPT | 541 | 23.48% [19.96%, 26.86%] | 0% by construction |
| SemEval UniXcoder | 541 | 18.30% [15.73%, 20.85%] | 0% by construction |

## Interpretation safeguards

- Confidence intervals for **differences** are calculated directly with the **same resampled problem IDs**, rather than subtracting endpoints of independent CIs.
- Zero exclusion is an *exploratory* signal only; many correlated comparisons are reported and no multiple-testing adjustment is applied.
- GPT/Qwen model contrasts cannot identify a causal generator effect because different CodeNet problems were used.
- Normalization produced identical canonical strings for every validated edited/original pair, so zero *normalized edit-induced* differences are structurally guaranteed. Absolute AUROC may still decline.
- Normalization was applied without recalibrating thresholds, preserving the held-out evaluation protocol; threshold-dependent metrics on canonicalized input warrant caution.
- See CSV outputs for detector contrasts, generator contrasts, subgroup/style changes and BA comparisons.
