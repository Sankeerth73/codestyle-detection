# Experimental results index

This directory contains selected final research outputs and scripts. Folders retain their original stage identifiers so data lineage can be audited without rewriting the completed pipeline.

| Study stage | Primary evidence |
|---|---|
| Baseline scoring | [`task24_main/task24_verified_300_scores.csv`](task24_main/task24_verified_300_scores.csv) |
| Locked calibration | [`task25_calibration/task25_LOCKED_thresholds.json`](task25_calibration/task25_LOCKED_thresholds.json) |
| Held-out performance | [`task26_evaluation/task26_heldout_metrics.csv`](task26_evaluation/task26_heldout_metrics.csv) |
| Style-edit inventory | [`task28_edits/task28_candidate_inventory.csv`](task28_edits/task28_candidate_inventory.csv) |
| Accepted edit validation | [`task29_validation/results/task29_validated_changed_edits.jsonl`](task29_validation/results/task29_validated_changed_edits.jsonl) |
| Edited-program scores | [`task30_edits/task30_verified_541_scores.csv`](task30_edits/task30_verified_541_scores.csv) |
| Robustness | [`task31_robustness/task31_matched_auroc_balanced_accuracy.csv`](task31_robustness/task31_matched_auroc_balanced_accuracy.csv) |
| Canonicalization | [`task32_normalization/task32_summary.json`](task32_normalization/task32_summary.json) |
| Normalization evaluation | [`task33_normalization/task33_matched_robustness_comparisons.csv`](task33_normalization/task33_matched_robustness_comparisons.csv) |
| Bootstrap uncertainty | [`task34_statistics/task34_results_summary.md`](task34_statistics/task34_results_summary.md) |
| Anomaly and limitations audit | [`task35_investigation/task35_results_summary.md`](task35_investigation/task35_results_summary.md) |
| Supplemental bias and multiplicity checks | [`remediation_1_2_12/remediation_results_summary.md`](remediation_1_2_12/remediation_results_summary.md) |
| Consolidated report | [`task36_final/task36_final_results.md`](task36_final/task36_final_results.md) |

**Publication scope:** consolidated outputs and the scripts needed to understand the reported workflow are included. Individual job logs, overlapping score shards, temporary checkpoints, and the full local evidence ZIP are deliberately excluded. For exact manuscript claims, use the final summaries and the adjusted nine-test robustness table rather than exploratory preliminary outputs.
