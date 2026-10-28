# Nana — Task 3 checker

This is a new replacement for the missing Week 2 Task 3 script. It adapts the
container approach and output comparison rule in your partner's
`scripts/validate_codenet.py`. It does not implement Task 4's `edits` command.
Python's standard library is enough; there are no pip requirements.

## 1. Prepare on your laptop

Download `Nana_Task3_Checker.zip`. In Terminal, enter the **root of your cloned
codestyle-detection repository** — the folder containing `data/`, `scripts/`, and
`Nana_Task2A/`. Run these commands separately; stop if one reports an error:

```sh
git status
git pull --ff-only
unzip -n ~/Downloads/Nana_Task3_Checker.zip
python3 pilot/prepare_task3.py
cd pilot
python3 check_function.py tests --dry-run
```

If you downloaded the ZIP somewhere else, change its path in the unzip command.
If Git asks you to resolve local changes before pulling, handle those before
continuing. Do not force the pull.

Setup copies your original AI JSONL files byte for byte, selects the exact 24
human records, and extracts just their 48 input/output files from
`data/week1_human_dataset_complete.zip`. It refuses conflicting existing files.
It verifies source hashes, the original alternating assignment, Qwen's paired
human submission IDs, and agreement with Nana's existing 12 tests.

The dry run should verify **24 human/AI pairs, 48 programs, and 24 sample
input/output pairs**. It does not execute any solution or contact an API.

Commit and push the prepared folder so RC can receive it:

```sh
git add -- check_function.py prepare_task3.py TASK3_README.md pilot_human.jsonl ai_gpt.jsonl ai_qwen.jsonl tests/
git diff --cached --stat
git commit -m "Prepare shared Task 3 checker and 24 paired inputs"
git push
```

These Git commands run from `pilot/`, after the `cd pilot` command above.

## 2. Open your project on RC

Log in to https://ood.explorer.northeastern.edu/ and open Explorer Shell Access.
Go to the **RC copy** of the repository, then run:

```sh
git pull --ff-only
srun --time=00:30:00 --job-name=task3 --partition=courses --pty /bin/bash
cd pilot
apptainer version
ls -lh ../containers/python312.sif
```

This is a CPU job; you do not need a GPU. If the repository has not yet been
cloned on RC, clone the same GitHub repository in your own course directory
first. The laptop's path will not be the RC path.

Your partner's Week 1 runner refers to `containers/python312.sif`, but the
uploaded project does not contain this container. Reuse his existing Python
3.12 container on RC if possible. Pass its actual absolute path with `--image`
if it lives elsewhere. `ls` reporting a missing file is a setup issue, not a
failed AI solution.

If there is no existing container, create one **inside the CPU job**, from the
repository root, with:

```sh
mkdir -p containers
apptainer pull containers/python312.sif docker://python:3.12-slim
```

Then return to `pilot/`. This image tag can change; the checker records the
image SHA-256 and exact Python version. Report if a new image differs from the
one used for Week 1. Do not add the `.sif` container to Git.

If `apptainer` is unavailable, check the course's module instructions or ask
your partner which module he loaded. If the containment preflight fails, retain
the error and resolve the RC configuration. The checker never switches to
running candidates directly on the host.

## 3. Run Task 3 on the CPU compute node

From `pilot/`:

```sh
python3 check_function.py tests --dry-run
python3 check_function.py tests --image ../containers/python312.sif
```

An existing Python 3.12 container at another location can be used instead:

```sh
python3 check_function.py tests --image /actual/path/to/python312.sif
```

The script requires Linux, a Slurm job, and Apptainer. It first checks a harmless
probe, then runs both programs for every problem in separate contained runs.
Default limits match the supplied Week 1 runner: 3 CPU seconds (4 hard), 8 wall
seconds, 256 MiB address space, and 1 MiB each for stdout/stderr files.
The container has its home and site bind mounts disabled, isolated PID/network
namespaces, and only the candidate directory and temporary work directory
explicitly bound. API keys and container environment overrides are not inherited.

No AI answer is regenerated or repaired. Both code strings remain unchanged.
Previous PASS/FAIL/TIMEOUT/NOT_RUN metadata is preserved as provenance and is
not accepted as a fresh test result. The shared tests are the explicit files
under `pilot/tests/`; paths stored in the two AI schemas are not followed.

The runner compares exact bytes, then whitespace-separated tokens, matching
Week 1. It uses no floating-point tolerance. This may accept whitespace layout
differences or reject numerically equivalent formatting; retain this rule for
both models and document it. These are the supplied Week 1 sample files, not
the complete CodeNet judging tests or every example from each description.

## 4. Review and share the results

Three new files appear only after a completed run:

| File | Meaning |
| --- | --- |
| `pilot_set.jsonl` | Only problems where both programs pass; two records per retained pair |
| `validation_results.jsonl` | Human/AI statuses for every problem, including failures and timeouts |
| `validation_summary.json` | Pair counts, status counts, limits, input hashes, and container version |

To read the summary:

```sh
python3 -m json.tool validation_summary.json
```

Statuses include PASS, PASS_WHITESPACE_NORMALIZED, WRONG_OUTPUT, SYNTAX_ERROR,
RUNTIME_ERROR, TIMEOUT, and OUTPUT_LIMIT. A container startup/infrastructure error
stops the run and is not classified as a failed solution. Passing the sample
files does not establish full algorithmic correctness.

Fewer than 20 passing pairs is explicitly allowed by your Week 2 task sheet.
Record the actual counts. Keep your partner's expanded 20-problem pilot separate
unless you both document a new selection; do not silently substitute passing
examples or modify failed answers.

The output schema has common fields `sample_id`, `pair_id`, `problem_id`,
`language`, `label` (`human` or `machine`), `generator`, `code`, validation status,
and hashes. The complete input record is preserved under `original_record`.
Future style/detector scripts must use this schema or an explicit adapter;
compatibility with the missing original Week 2 scripts has not been verified.

The checker refuses to overwrite results. A deliberate repeat must use a new
directory and report which run is used:

```sh
python3 check_function.py tests --image ../containers/python312.sif --out-dir runs/task3_repeat1
```

After the first completed run, from `pilot/`:

```sh
git add -- pilot_set.jsonl validation_results.jsonl validation_summary.json
git diff --cached --stat
git commit -m "Record shared Task 3 validation results"
git push
```

The kit was checked against the uploaded project for schema compatibility,
24-problem coverage, input preservation, and controlled validator outcomes.
The actual human/AI programs were not executed while preparing it here.
The RC container preflight and real functionality run remain to be done on RC.

Reference documentation:

- https://rc-docs.northeastern.edu/en/latest/classroom/class_guide.html
- https://rc-docs.northeastern.edu/en/latest/containers/apptainer.html
- https://apptainer.org/docs/user/main/cli/apptainer_exec.html
