# Detecting Machine-Generated Code Under Distribution Shift

Research project · CS 6983 · Fall 2026

## Overview

This project evaluates how reliably automated detectors distinguish human-written Python programs from AI-generated programs, and how that performance changes when code is modified without intentionally changing its behavior. We compare three detection approaches, measure robustness to controlled style edits, and evaluate a deterministic code-normalization countermeasure. Detector decision thresholds are selected on a separate calibration partition and held fixed for evaluation.

## Research questions

1. How well do the selected detectors distinguish human and machine-generated code on held-out programs?
2. How do formatting, identifier renaming, and comment changes affect detector performance?
3. Do the observed effects vary between detectors and generator subsets?
4. Does normalizing source-code style restore robust detection?

## Dataset and evaluation design

- **Source:** IBM Project CodeNet human submissions and corresponding AI-generated solutions.
- **Original programs:** 300, covering 150 distinct CodeNet problems: 150 human submissions, 75 GPT-4o-mini generations, and 75 Qwen2.5-Coder-7B-Instruct generations.
- **Calibration:** 50 problem pairs (100 programs). Thresholds were selected using this partition only.
- **Held-out evaluation:** 100 different problem pairs (200 programs). No repeated problem IDs or identical-code hashes were detected between partitions.
- **Style edits:** formatting, identifier naming, and comments, applied independently to held-out originals. Of 600 candidates, 541 changed edits passed the specified sample-output validation, 45 matched failures remained unverified, and 14 made no change.

The GPT and Qwen subsets use different problems. Their observed performance differences therefore should **not** be interpreted as controlled, causal model-to-model comparisons.

## Detectors and methods

| Component | Role |
|---|---|
| Binoculars | Zero-shot model-based detection score |
| Fast-DetectGPT | Zero-shot probability-based detection score |
| SemEval UniXcoder | Supervised code-classification score |
| Sample execution + AST audit | Check that intended style-only edits preserve the tested behavior and expected code structure |
| Deterministic normalization | Standardize formatting, remove comments, and normalize identifiers |
| Paired problem-cluster bootstrap | Quantify uncertainty while preserving the dependence of edits on their originals |

All evaluation-stage classifications use the **locked calibration thresholds** in [`results/task25_calibration/task25_LOCKED_thresholds.json`](results/task25_calibration/task25_LOCKED_thresholds.json).

## Main findings

### Held-out baseline discrimination

| Detector | AUROC | 95% problem-cluster bootstrap CI |
|---|---:|---:|
| Binoculars | 0.8042 | [0.7486, 0.8555] |
| Fast-DetectGPT | 0.8061 | [0.7486, 0.8603] |
| SemEval UniXcoder | 0.8959 | [0.8589, 0.9309] |

### Robustness and normalization

- Style edits reduced AUROC in most matched comparisons. **Eight of nine** detector-by-edit AUROC reductions retained intervals below zero after a Bonferroni adjustment for nine primary comparisons. The exception was Binoculars with comment edits.
- All 541 accepted edits normalized to the same canonical text as their corresponding normalized original. This equality is **by construction**, not evidence that normalized detectors are more accurate.
- On the verified matched subsets, normalization substantially **reduced** detector AUROC relative to the raw originals. It is therefore a negative result for this particular uncalibrated normalization approach.
- Adding unchanged edits as zero-change controls did not reverse the direction of the nine primary robustness effects.

The final numerical tables, adjusted intervals, and limitations are indexed in [`results/README.md`](results/README.md).

## Repository guide

| Location | Contents |
|---|---|
| `data/` | Original dataset manifests, generator outputs, and frozen calibration/evaluation partitions |
| `Nana_Task2A/` and `pilot/` | Earlier code generation, validation, and pilot experiments retained from the project history |
| `scripts/` | Main-study generation and functional-checking utilities |
| `results/task24_main/`–`results/task26_evaluation/` | Detector scoring, calibration, and held-out evaluation |
| `results/task28_edits/`–`results/task31_robustness/` | Style-edit creation, validation, scoring, and robustness analysis |
| `results/task32_normalization/`–`results/task34_statistics/` | Normalization, evaluation, and bootstrap uncertainty |
| `results/remediation_1_2_12/` | Supplementary AST audit, sensitivity analysis, and multiple-comparison correction |
| `results/task35_investigation/` and `results/task36_final/` | Audited limitations and final research summaries |

The numbered analysis directories preserve the stages and source paths used in the experiments. **Only selected code and evidence are published**; temporary scoring shards, scheduler logs, local checkpoints, transfer archives, model weights, and environment-specific caches are not included.

## Reproducibility and computing requirements

The repository provides selected source code, frozen splits, key analysis inputs, final scores, and summary tables. It is a research artifact rather than a one-command deployment. Full detector re-scoring requires the relevant upstream model dependencies and an appropriately provisioned compute environment; the original runs used a Python/Apptainer-based HPC workflow with GPUs for inference. Script inputs and outputs are organized by experimental stage. The final research report records methodological choices and limitations.

Sample-based behavioral validation used the same available CodeNet example for original and edited programs, with bounded execution. An independent AST audit checked all 600 transformation candidates. **Neither check proves equivalence for all possible inputs**; incorrect baseline programs were retained when their edits reproduced the baseline output on the supplied test. Source-level and pretraining-data contamination cannot be entirely excluded.

## Interpretation and limitations

The primary findings concern these detectors, generators, CodeNet tasks, and controlled modifications; they do not establish universal code-authorship detection performance. Incomplete generation provenance for some records, differing GPT/Qwen problem sets, SemEval truncation and score saturation, and the exclusion of behavior-unverified edits constrain interpretation. The mechanism behind the normalization performance decline has not been established. Statistical intervals for the nine primary edit comparisons were adjusted for multiplicity; other subgroup analyses remain exploratory.

See [`results/task35_investigation/task35_results_summary.md`](results/task35_investigation/task35_results_summary.md) and [`results/task36_final/task36_reproducibility_and_claims.md`](results/task36_final/task36_reproducibility_and_claims.md) for details.

## Data and model attribution

Project CodeNet and the named detection/generation models are third-party resources and retain their respective terms and licenses. This repository does not redistribute model weights. Refer to the accompanying paper for citations, experimental details, and required project disclosures.
