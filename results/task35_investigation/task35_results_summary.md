# Task 35 — Investigation of unusual findings and limitations

**Evidence:** audited immutable Task24/25/30/32/33/34 outputs. This is an investigative diagnostic, not a new detector experiment.

## Verified cross-stage checks

- 200 held-out originals and 541 validated edits match exact parent IDs, hashes and assigned labels.
- All 541 edited canonical texts match their independently normalized parent canonical texts. The resulting zero edit-to-parent normalized score difference is **by construction**, not proof that normalized code detects authorship better.
- 185 normalized originals preserved their original successful sample output; 15 had a baseline failure and remain behavior-unverified. **None of the 541 primary validated edits belongs to those 15 parents.**
- The Task25 thresholds remain fixed; all analyzed samples belong to the held-out evaluation split, not calibration.
- All-100-pair AUROCs below are **diagnostics only** because normalized behavior was unverified for 15 programs. Primary edit-type results use the behavior-verified matched problem sets.

## Large AUROC decline after normalization — verified observation, cause not established

| Detector | Edit type | Matched pairs | Raw original AUROC | Raw edited AUROC | Normalized AUROC |
|---|---|---:|---:|---:|---:|
| Binoculars | comments | 85 | 0.8025 | 0.7521 | 0.4328 |
| Binoculars | format | 79 | 0.8218 | 0.6667 | 0.4158 |
| Binoculars | naming | 78 | 0.8046 | 0.7041 | 0.4408 |
| Fast-DetectGPT | comments | 85 | 0.7911 | 0.7125 | 0.5655 |
| Fast-DetectGPT | format | 79 | 0.7973 | 0.6626 | 0.5571 |
| Fast-DetectGPT | naming | 78 | 0.7904 | 0.6731 | 0.5901 |
| SemEval UniXcoder | comments | 85 | 0.8947 | 0.8615 | 0.5359 |
| SemEval UniXcoder | format | 79 | 0.9170 | 0.7444 | 0.5326 |
| SemEval UniXcoder | naming | 78 | 0.8910 | 0.8798 | 0.5143 |

**Interpretation:** style normalization removed the experimental edit differences, but the detector rankings on normalized text were substantially worse than on raw originals. This is a negative outcome for an uncalibrated normalization countermeasure, not evidence that a new score threshold would fix it.
Possible explanations requiring controlled follow-up include removal of predictive style features, a distribution shift induced by canonicalization, and detector sensitivity to common transformed code templates. These are **hypotheses**, not established causal mechanisms. Do not reverse model-score direction or refit thresholds using these held-out labels.

## SemEval score saturation and fixed-threshold sensitivity

The Task25 SemEval threshold is **0.9995661675950592**. Its output is a model score labeled P(machine), **not a demonstrated calibrated posterior probability**. Counts at extremes are shown below.

| Stage | True class | n | <=0.001 | >=0.999 | >=0.9999 | Median score |
|---|---|---:|---:|---:|---:|---:|
| raw_original | human | 100 | 48 | 17 | 1 | 0.269301 |
| raw_original | AI | 100 | 12 | 80 | 62 | 0.999932 |
| raw_validated_edit | human | 291 | 168 | 47 | 8 | 0.000019 |
| raw_validated_edit | AI | 250 | 93 | 142 | 105 | 0.999730 |
| normalized_original | human | 100 | 61 | 4 | 0 | 0.000024 |
| normalized_original | AI | 100 | 73 | 5 | 0 | 0.000027 |

Score saturation alone is not a software failure. Confidence calibration, class-conditional score distributions, and out-of-distribution effects should not be conflated. Model logits/probability reliability cannot be diagnosed from aggregate score tables alone.

## Original-to-normalized prediction changes (Task25 thresholds unchanged)

| Detector | True class | n | Changed prediction | Correct→wrong | Wrong→correct |
|---|---|---:|---:|---:|---:|
| Binoculars | human | 100 | 20 | 7 | 13 |
| Binoculars | AI | 100 | 63 | 62 | 1 |
| Fast-DetectGPT | human | 100 | 30 | 2 | 28 |
| Fast-DetectGPT | AI | 100 | 60 | 60 | 0 |
| SemEval UniXcoder | human | 100 | 13 | 0 | 13 |
| SemEval UniXcoder | AI | 100 | 72 | 72 | 0 |

The per-program differences and 25 high-priority examples per detector are saved as CSV files for source-level review. Score changes do not by themselves identify an implementation bug.

## Behavioral validation and sampling limits

- See `task35_normalized_behavior_exceptions_15.csv` for the exact 15 programs with unverified behavior (not known to be corrupted).
- The accepted style edits and normalized counterparts were compared on the available CodeNet sample tests. These tests do not prove equivalence for all inputs or reveal every possible identifier-renaming hazard.
- Primary robustness matched comparisons were restricted to problems with successful human and AI parent checks; this can create selection effects.

## Provenance, leakage and experimental design limitations (carried from Task19)

- Fourteen Qwen main-program records have incomplete generation settings/timestamps; five image-related Qwen prompts lack documentation of visual handling; 12 pilot Qwen records have limited provenance.
- GPT pilot temperature 0.0 differs from main temperature 0.2. Image inputs are not fully archived with the frozen scoring dataset.
- There was no detected identical-code hash, repeated problem ID, or close text match across calibration/evaluation. These checks do not exclude semantic duplicates, public CodeNet pretraining exposure, or broader contamination.
- The GPT and Qwen held-out sets cover **different problems**, so differences do not isolate generator model effects.
- SemEval has a maximum input length of 512 tokens in recorded detector configuration; truncation can obscure relevant code and deserves disclosure when interpreting model behavior.
- Task34 CIs are exploratory; many related comparisons were made without multiplicity correction. Zero exclusion is not formal familywise significance.

## Guardrails for paper claims

**Supported:** style edits reduced AUROC in most matched comparisons; canonicalization eliminated edit-induced text differences; canonicalization sharply reduced raw-text-trained detector AUROC on the tested normalized subset.

**Not supported:** proof that all normalized code is functionally equivalent; proof of the mechanism behind the AUROC decrease; calibrated probability interpretation of SemEval; causal GPT-versus-Qwen superiority; absence of all leakage or pretraining contamination.

## Follow-up disposition

- No mandatory regeneration, threshold refitting or further detector runs are needed to document Task35 limitations.
- Researcher may inspect `task35_priority_review_samples.csv` for illustrative cases before manuscript drafting; treat the CSV as a **triage list**, not completed manual inspection.
- Task36 should archive this report, source hashes, Task19 limitations, Task34 CIs, and verified numeric results together.
