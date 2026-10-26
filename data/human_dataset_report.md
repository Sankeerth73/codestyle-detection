# Human-Written Code Dataset — Week 1

## Research Project
Detecting Machine-Generated Code Under Distribution Shift
with Calibrated Baselines

## Dataset Source
IBM Project CodeNet

## Selection Criteria
- Python submissions labeled Accepted in CodeNet
- Submitted before January 2021
- One submission per programming problem
- Available problem descriptions and sample input/output
- Python 3 syntax compatibility
- Successful execution against available sample tests

## Collection and Validation
- Initial programs selected: 150
- Initial programs passing sample tests: 140
- Reserve candidates tested: 19
- Reserve candidates passing sample tests: 18
- Passing reserve replacements selected: 10
- Final dataset size: 150
- Distinct programming problems: 150
- Distinct source SHA-256 hashes: 150

## Final Validation Results
{'PASS': 150}

## Output
data/human_code.jsonl

## Validation Limitations
Passing the available sample tests does not establish
correctness for all possible inputs.

CodeNet Accepted labels refer to the original judging
environment. Runtime behavior may differ under Python 3.12.

## Reproducibility
The project retains the source files, available problem
descriptions, sample input/output files, validation scripts,
and validation result CSV files.
