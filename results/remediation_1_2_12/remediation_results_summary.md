# Improvements for limitations 1, 2 and 12

This is a *read-only supplemental audit*, not a replacement of the frozen primary analyses.

## 1. Functional-equivalence evidence

- The existing Task28 transformation was independently audited on all 600 candidates using AST structural checks (including reverse-mapped variable renames).
- Formatting and comment changes preserve the parsed syntax tree; naming changes recover the original AST after reversing the recorded variable-renaming map.
- **This is stronger static evidence, not proof of full semantic equivalence.** Python dynamic behavior, introspection and uncovered inputs remain possible limits.
- Task29 still uses only one CodeNet sample per problem. Additional independent, valid input/output fixtures and sandboxed execution are needed before claiming broader behavioral validation.

## 2. Selection-bias sensitivity

- Successful-parent sensitivity includes unchanged edits as zero-effect identity controls, while still excluding baseline-failure programs whose behavior was not verified.
- This avoids silently treating no-change candidates as changed style edits. Original-failure exclusions remain a documented limitation.

| Detector | Edit | Primary pairs | Primary delta AUROC | Sensitivity pairs | Sensitivity delta AUROC | Selected baseline AUROC minus all-100 baseline |
|---|---|---:|---:|---:|---:|---:|
| Binoculars | format | 79 | -0.1551 | 85 | -0.1435 | +0.0176 |
| Fast-DetectGPT | format | 79 | -0.1348 | 85 | -0.1271 | -0.0088 |
| SemEval UniXcoder | format | 79 | -0.1726 | 85 | -0.1376 | +0.0211 |
| Binoculars | naming | 78 | -0.1004 | 85 | -0.1031 | +0.0004 |
| Fast-DetectGPT | naming | 78 | -0.1174 | 85 | -0.1255 | -0.0157 |
| SemEval UniXcoder | naming | 78 | -0.0112 | 85 | -0.0102 | -0.0049 |
| Binoculars | comments | 85 | -0.0504 | 85 | -0.0504 | -0.0017 |
| Fast-DetectGPT | comments | 85 | -0.0786 | 85 | -0.0786 | -0.0150 |
| SemEval UniXcoder | comments | 85 | -0.0332 | 85 | -0.0332 | -0.0012 |

## 12. Multiple-comparison adjustment

- The **nine combined** detector-by-edit AUROC effects are treated as one primary family (3 detectors × 3 edit types).
- Recomputed **5,000** paired problem-cluster bootstrap replicates, preserving GPT/Qwen proportions. RNG seed 341212.
- Two-sided Bonferroni simultaneous percentile intervals use 1−0.05/9 = **99.444% confidence** for each comparison (approximate familywise 95% coverage under bootstrap assumptions).
- **8/9** Bonferroni-adjusted intervals exclude zero; prior unadjusted 95% results cannot be presented as familywise significance.
- The 18 generator-subgroup comparisons and other exploratory metrics remain exploratory; do not extend corrected claims to them. This correction is conservative and does not establish causal inference.

| Detector | Edit | Change in AUROC | Adjusted interval (99.444%) | Excludes zero? |
|---|---|---:|---|---|
| Binoculars | comments | -0.0504 | [-0.1279, 0.0209] | No |
| Binoculars | format | -0.1551 | [-0.2157, -0.1003] | Yes |
| Binoculars | naming | -0.1004 | [-0.1636, -0.0378] | Yes |
| Fast-DetectGPT | comments | -0.0786 | [-0.1628, -0.0002] | Yes |
| Fast-DetectGPT | format | -0.1348 | [-0.1868, -0.0897] | Yes |
| Fast-DetectGPT | naming | -0.1174 | [-0.1858, -0.0626] | Yes |
| SemEval UniXcoder | comments | -0.0332 | [-0.0663, -0.0054] | Yes |
| SemEval UniXcoder | format | -0.1726 | [-0.2920, -0.0625] | Yes |
| SemEval UniXcoder | naming | -0.0112 | [-0.0252, -0.0020] | Yes |

## Important remaining limitations

- Additional independent executable test inputs for each CodeNet problem are not included in this package. Do not claim universal equivalence.
- The analysis cannot infer scores for the excluded behavior-unverified edits. It does not eliminate their potential selection bias.
- All results are observational comparisons on non-random style transforms; the Bonferroni correction addresses multiplicity, not causality.
- Earlier research outputs and Task25 thresholds must not be overwritten. Add this as an amendment to Task36 and to the manuscript limitations.
