# Task 31 — Style robustness results

## Design and verification

- 541 validated changed edits scored by three previously verified detectors (1,623 paired score comparisons).
- Task24 original score hashes, Task25 locked thresholds, Task26 baseline metrics, and Task30 verified score hashes checked.
- The 50 calibration problems are excluded; the thresholds were **not refitted**.
- AUROC comparisons use only problem/edit-type strata where **both human and AI edits are validated**, and compare against exactly the same original program IDs.
- AUROC deltas are **edited − original**; negative means lower discrimination.

## Matched AUROC and balanced accuracy changes

| Detector | Edit | Group | Matched pairs | Original AUROC | Edited AUROC | Δ AUROC | Original BA | Edited BA | Δ BA |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| Binoculars | format | Combined | 79 | 0.8218 | 0.6667 | -0.1551 | 0.7468 | 0.6392 | -0.1076 |
| Fast-DetectGPT | format | Combined | 79 | 0.7973 | 0.6626 | -0.1348 | 0.7152 | 0.6013 | -0.1139 |
| SemEval UniXcoder | format | Combined | 79 | 0.9170 | 0.7444 | -0.1726 | 0.8228 | 0.5190 | -0.3038 |
| Binoculars | format | GPT | 47 | 0.8710 | 0.6845 | -0.1865 | 0.8085 | 0.6596 | -0.1489 |
| Fast-DetectGPT | format | GPT | 47 | 0.8560 | 0.7085 | -0.1476 | 0.7872 | 0.6489 | -0.1383 |
| SemEval UniXcoder | format | GPT | 47 | 0.9325 | 0.7931 | -0.1394 | 0.8298 | 0.5319 | -0.2979 |
| Binoculars | format | Qwen | 32 | 0.7461 | 0.6338 | -0.1123 | 0.6562 | 0.6094 | -0.0469 |
| Fast-DetectGPT | format | Qwen | 32 | 0.7031 | 0.6123 | -0.0908 | 0.6094 | 0.5312 | -0.0781 |
| SemEval UniXcoder | format | Qwen | 32 | 0.8965 | 0.6543 | -0.2422 | 0.8125 | 0.5000 | -0.3125 |
| Binoculars | naming | Combined | 78 | 0.8046 | 0.7041 | -0.1004 | 0.7436 | 0.6282 | -0.1154 |
| Fast-DetectGPT | naming | Combined | 78 | 0.7904 | 0.6731 | -0.1174 | 0.7179 | 0.5769 | -0.1410 |
| SemEval UniXcoder | naming | Combined | 78 | 0.8910 | 0.8798 | -0.0112 | 0.8077 | 0.8013 | -0.0064 |
| Binoculars | naming | GPT | 43 | 0.8572 | 0.7610 | -0.0963 | 0.8140 | 0.6512 | -0.1628 |
| Fast-DetectGPT | naming | GPT | 43 | 0.8545 | 0.7155 | -0.1390 | 0.8023 | 0.5698 | -0.2326 |
| SemEval UniXcoder | naming | GPT | 43 | 0.9173 | 0.9113 | -0.0059 | 0.8256 | 0.8023 | -0.0233 |
| Binoculars | naming | Qwen | 35 | 0.7380 | 0.6359 | -0.1020 | 0.6571 | 0.6000 | -0.0571 |
| Fast-DetectGPT | naming | Qwen | 35 | 0.6988 | 0.6196 | -0.0792 | 0.6143 | 0.5857 | -0.0286 |
| SemEval UniXcoder | naming | Qwen | 35 | 0.8588 | 0.8343 | -0.0245 | 0.7857 | 0.8000 | +0.0143 |
| Binoculars | comments | Combined | 85 | 0.8025 | 0.7521 | -0.0504 | 0.7412 | 0.7059 | -0.0353 |
| Fast-DetectGPT | comments | Combined | 85 | 0.7911 | 0.7125 | -0.0786 | 0.7059 | 0.6235 | -0.0824 |
| SemEval UniXcoder | comments | Combined | 85 | 0.8947 | 0.8615 | -0.0332 | 0.8059 | 0.7882 | -0.0176 |
| Binoculars | comments | GPT | 49 | 0.8617 | 0.7572 | -0.1045 | 0.8061 | 0.7041 | -0.1020 |
| Fast-DetectGPT | comments | GPT | 49 | 0.8563 | 0.7684 | -0.0879 | 0.7857 | 0.6837 | -0.1020 |
| SemEval UniXcoder | comments | GPT | 49 | 0.9242 | 0.8934 | -0.0308 | 0.8265 | 0.8163 | -0.0102 |
| Binoculars | comments | Qwen | 36 | 0.7222 | 0.7369 | +0.0147 | 0.6528 | 0.7083 | +0.0556 |
| Fast-DetectGPT | comments | Qwen | 36 | 0.6898 | 0.6235 | -0.0664 | 0.5972 | 0.5417 | -0.0556 |
| SemEval UniXcoder | comments | Qwen | 36 | 0.8557 | 0.8110 | -0.0448 | 0.7778 | 0.7500 | -0.0278 |

## Prediction flips (descriptive; multiple edits share parents)

| Detector | Edit | Group | Edits | Flips | Flip rate | Correct→Wrong | Wrong→Correct |
|---|---|---|---:|---:|---:|---:|---:|
| Binoculars | All | Combined | 541 | 114 | 21.07% | 80 | 34 |
| Binoculars | All | GPT | 289 | 63 | 21.80% | 52 | 11 |
| Binoculars | All | Qwen | 252 | 51 | 20.24% | 28 | 23 |
| Binoculars | format | Combined | 178 | 24 | 13.48% | 22 | 2 |
| Binoculars | format | GPT | 97 | 15 | 15.46% | 15 | 0 |
| Binoculars | format | Qwen | 81 | 9 | 11.11% | 7 | 2 |
| Binoculars | naming | Combined | 178 | 58 | 32.58% | 38 | 20 |
| Binoculars | naming | GPT | 93 | 34 | 36.56% | 25 | 9 |
| Binoculars | naming | Qwen | 85 | 24 | 28.24% | 13 | 11 |
| Binoculars | comments | Combined | 185 | 32 | 17.30% | 20 | 12 |
| Binoculars | comments | GPT | 99 | 14 | 14.14% | 12 | 2 |
| Binoculars | comments | Qwen | 86 | 18 | 20.93% | 8 | 10 |
| Fast-DetectGPT | All | Combined | 541 | 127 | 23.48% | 92 | 35 |
| Fast-DetectGPT | All | GPT | 289 | 75 | 25.95% | 60 | 15 |
| Fast-DetectGPT | All | Qwen | 252 | 52 | 20.63% | 32 | 20 |
| Fast-DetectGPT | format | Combined | 178 | 23 | 12.92% | 21 | 2 |
| Fast-DetectGPT | format | GPT | 97 | 17 | 17.53% | 15 | 2 |
| Fast-DetectGPT | format | Qwen | 81 | 6 | 7.41% | 6 | 0 |
| Fast-DetectGPT | naming | Combined | 178 | 63 | 35.39% | 42 | 21 |
| Fast-DetectGPT | naming | GPT | 93 | 40 | 43.01% | 31 | 9 |
| Fast-DetectGPT | naming | Qwen | 85 | 23 | 27.06% | 11 | 12 |
| Fast-DetectGPT | comments | Combined | 185 | 41 | 22.16% | 29 | 12 |
| Fast-DetectGPT | comments | GPT | 99 | 18 | 18.18% | 14 | 4 |
| Fast-DetectGPT | comments | Qwen | 86 | 23 | 26.74% | 15 | 8 |
| SemEval UniXcoder | All | Combined | 541 | 99 | 18.30% | 76 | 23 |
| SemEval UniXcoder | All | GPT | 289 | 54 | 18.69% | 43 | 11 |
| SemEval UniXcoder | All | Qwen | 252 | 45 | 17.86% | 33 | 12 |
| SemEval UniXcoder | format | Combined | 178 | 76 | 42.70% | 62 | 14 |
| SemEval UniXcoder | format | GPT | 97 | 43 | 44.33% | 36 | 7 |
| SemEval UniXcoder | format | Qwen | 81 | 33 | 40.74% | 26 | 7 |
| SemEval UniXcoder | naming | Combined | 178 | 5 | 2.81% | 3 | 2 |
| SemEval UniXcoder | naming | GPT | 93 | 2 | 2.15% | 2 | 0 |
| SemEval UniXcoder | naming | Qwen | 85 | 3 | 3.53% | 1 | 2 |
| SemEval UniXcoder | comments | Combined | 185 | 18 | 9.73% | 11 | 7 |
| SemEval UniXcoder | comments | GPT | 99 | 9 | 9.09% | 5 | 4 |
| SemEval UniXcoder | comments | Qwen | 86 | 9 | 10.47% | 6 | 3 |

## Methodological notes

The matched AUROC table and the all-edits flip table answer different questions. The first measures discrimination on matched human–AI problem pairs; the second counts outcomes for each individually validated edit.
The all-edits counts must **not** be treated as independent trials. Task34 should estimate uncertainty by resampling problem IDs or original program clusters, preserving the multiple edits per parent.
No conclusion about statistically significant detector differences can be drawn from these descriptive results alone.
Task29 validation checks one supplied sample and cannot prove general semantic equivalence.
GPT and Qwen use different problems, so their comparison is descriptive rather than causal.

Outputs: paired per-edit detail, flip summary, matched AUROC metrics, matched-pair inventory, and verification report.
