# Nana — Task 4: independent style edits and behavior checks

Start with the **11 passing pairs / 22 solutions** retained by Task 3.
The scripts plan 66 candidate records, one per original and edit type.
Every transformation starts from the unchanged original; changes are not stacked.
Keep the original 24-problem selection and all Task 3 results unchanged.

This kit adds `style_edits.py`, `check_edits.py`, `task4_common.py`, this guide,
and `requirements_task4.txt`. It reuses your existing `check_function.py`
container runner. The replacement Task 3 checker does not have the PDF's
`edits` subcommand, so the new command is `python3 check_edits.py` instead.

## 1. Put the new scripts in GitHub using your laptop

Download `Nana_Task4_Kit.zip` into your Mac's Downloads folder. In your Mac
Terminal, enter the **root of your cloned codestyle-detection repository**,
containing `pilot/`, `data/`, and `Nana_Task2A/`.
Run commands separately, and stop if a command reports an error:

```sh
git pull --ff-only
unzip -n ~/Downloads/Nana_Task4_Kit.zip
git add -- pilot/style_edits.py pilot/check_edits.py pilot/task4_common.py pilot/requirements_task4.txt pilot/TASK4_README.md
git diff --cached --stat
git commit -m "Add Task 4 style edits and behavior checks"
git push
```

The archive contains new scripts only. It does not replace your Task 3 checker,
data, or results. `unzip -n` will leave any existing same-named files untouched.
If a prior version of these Task 4 scripts already exists, inspect that conflict
before continuing rather than mixing versions.

## 2. Open the project on RC and request a fresh CPU session

Log in at https://ood.explorer.northeastern.edu/ and choose
**Clusters → Explorer Shell Access**. Enter the same project folder used for
Task 3. In the standard course directory layout, this command uses your actual
RC username:

```sh
cd "/courses/CS6983.202710/students/$(whoami)/codestyle-detection"
git pull --ff-only
srun --time=01:00:00 --job-name=task4 --partition=courses --cpus-per-task=1 --mem=2G --pty /bin/bash
```

Wait for allocation and a new prompt. This requests one CPU and 2 GiB for an
hour. No GPU is needed. The shared course files and the existing Python container
persist after a Slurm session ends.

If Git reports `gh` is missing, restore the CLI path you installed earlier:

```sh
export PATH="$HOME/tools/gh_2.103.2_linux_amd64/bin:$PATH"
gh auth setup-git
```

Then retry `git pull --ff-only`. Do not reauthenticate unless Git reports that
authentication is actually missing or expired.

## 3. Prepare a separate Python 3.12 environment

Your Task 3 container uses Python 3.12. Task 4 also uses Python 3.12 on the host
to parse source consistently; it does not change the validation container.
After the CPU session starts, from the repository root:

```sh
module load anaconda3/2024.06
python3 --version
```

The version must start with `Python 3.12`. If the module is unavailable or the
version differs, retain that output and resolve the course Python module first.

```sh
python3 -m venv "$HOME/tools/nana-task4-venv"
source "$HOME/tools/nana-task4-venv/bin/activate"
cd pilot
python3 -m pip install -r requirements_task4.txt
python3 -m black --version
```

The requirements pin Black 26.10.1 and its Python 3.12 dependencies. On later
sessions, load the module and activate this same environment; there is no need
to recreate it or reinstall dependencies unless they changed.

## 4. Check the inputs, then create the edits

From `pilot/` with the Task 4 environment active:

```sh
python3 style_edits.py --set pilot_set.jsonl --dry-run
python3 style_edits.py --set pilot_set.jsonl --out edited.jsonl
```

The dry run should report **22 originals and 66 planned candidates**.
Generation creates `edited.jsonl` and `edit_generation_summary.json`.
It parses/formats text and does not execute any solution or make model/API calls.

An entry can be CHANGED, NO_CHANGE, or GENERATION_ERROR. Unchanged/failed edits
remain in the audit file but will not be counted as accepted edits. Static
checks of the original source corresponding to the 11 retained IDs produced:

| Type | Changed candidates | Unchanged/skipped candidates |
| --- | ---: | ---: |
| Formatting | 20 | 2 already formatted |
| Naming | 21 | 1 skipped for dynamic name access |
| Comments | 22 | 0 |

These are transformation counts, **not behavior-validation results**. Your
actual files and the RC validation determine the final counts.

## 5. Verify edits and run unchanged-code controls

Keep using **the same** `containers/python312.sif` used in Task 3. Do not pull a
new image. The checker verifies its SHA-256 against `validation_summary.json`.

```sh
python3 check_edits.py --set pilot_set.jsonl --edited edited.jsonl --dry-run
python3 check_edits.py --set pilot_set.jsonl --edited edited.jsonl --image ../containers/python312.sif
```

The checker verifies the Task 3 kept IDs, original code hashes, sample hashes,
and deterministic candidate transformations. It then runs each original once
as a baseline and once more unchanged as an identity/noise control. Both must
pass the original sample test and produce identical stdout. Each changed edit
must also pass that test and match the original stdout **byte for byte**.

It reuses the existing Apptainer isolation and the exact Task 3 CPU, memory,
wall-time, and output-size limits. Actual solution execution is restricted to
a Linux Slurm session. Container setup failures stop the run; they are not
recorded as code failures. No repair or regeneration is performed.

If an original fails or its unchanged rerun differs, all of its changed edits
are dropped and the control issue is recorded. Formatting/naming no-ops are
dropped separately, not presented as successful style changes.

## 6. Review the results

```sh
python3 -m json.tool edit_validation_summary.json
```

| File | Contents |
| --- | --- |
| `edited.jsonl` | All 66 attempted candidate records and generation statuses |
| `edit_generation_summary.json` | Transformation counts and versions |
| `edited_checked.jsonl` | Changed edits that passed behavior and identity checks |
| `edit_validation_results.jsonl` | One KEEP/DROP result per candidate, including reasons |
| `identity_controls.jsonl` | The baseline and unchanged rerun for all 22 originals |
| `edit_validation_summary.json` | Retained/dropped counts by type, controls, labels, versions, and hashes |

Record retained/dropped counts for **each edit type**, and the number of stable
identity controls. These counts go in your progress report. NO_CHANGE and
GENERATION_ERROR drops are separated from output or runtime failures.

Files are created exclusively: scripts refuse to overwrite existing outputs.
Do not delete results just to rerun. For an intentional additional run, create
a separately named output location and preserve/report which run is used:

```sh
mkdir -p runs/task4_repeat1
python3 style_edits.py --out runs/task4_repeat1/edited.jsonl --summary runs/task4_repeat1/edit_generation_summary.json
python3 check_edits.py --edited runs/task4_repeat1/edited.jsonl --out-dir runs/task4_repeat1
```

## 7. Push completed results

From `pilot/`:

```sh
git add -- edited.jsonl edit_generation_summary.json edited_checked.jsonl edit_validation_results.jsonl identity_controls.jsonl edit_validation_summary.json
git diff --cached --stat
git commit -m "Complete Task 4 style edits and behavior checks"
git push
```

Only proceed to Task 5's shared random manual sample after these checks finish.
The manual review is still needed: passing the supplied sample files does not
prove equivalence on every possible input. This kit does not implement Task 5
or the detector/metrics scripts.

## Transformation details for the methods/progress notes

- **Formatting:** pinned Black, stable mode, line length 88, Python 3.12 target,
  string normalization disabled, Black's safety checks enabled. A stricter AST
  comparison and comment-content/order check skip changes beyond layout.
- **Naming:** token-span replacements of bound variable names and their Name
  references. Snake case changes to camel case and vice versa. A one-word name
  gains `Value`; collisions get a numeric suffix. Function/parameter names,
  imports, attributes, built-ins, global/nonlocal declarations, class scopes,
  pattern/exception bindings, and variables inside f-strings are left alone.
  Reflection/dynamic name access skips naming for that original. An inverse
  rename must recover the original AST. This is a conservative pilot policy,
  not a general refactoring engine.
- **Comments:** remove ordinary comment tokens, preserving surrounding source,
  shebangs, encoding declarations, strings, and docstrings. If there are no
  ordinary comments, insert the same fixed neutral comment for both labels.
  No author/model label is inserted into the solution source. AST must match.

The generated records keep `sample_id`, `original_sample_id`, `pair_id`,
`problem_id`, `label`, `generator`, `edit_type`, `code`, hashes, transformation
details, and validation status. Detector scripts should use this explicit
schema. Originals remain available in `pilot_set.jsonl` for baseline scores.

This kit was tested with the 22 original source strings corresponding to the
retained IDs and with controlled validator fixtures. No real solution program
was executed while preparing it here; the RC run remains to be completed.

References:

- https://black.readthedocs.io/en/stable/usage_and_configuration/the_basics.html
- https://docs.python.org/3.12/library/tokenize.html
- https://docs.python.org/3.12/library/ast.html
- https://rc-docs.northeastern.edu/en/latest/classroom/class_guide.html
- https://rc-docs.northeastern.edu/en/latest/software/systemwide/module_list.html
