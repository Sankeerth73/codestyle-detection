# Nana - Task 2A

Goal: generate one original Python solution for each of Nana's 12 assigned
CodeNet problems using GPT-4o-mini, then hand the original outputs to the
validation stage. This package does not run generated code.

## What is included

- generate_ai_code.py: a new generator adapted to your supplied CSV and HTML.
- prompt.txt: one editable generation prompt used for every problem.
- nana_12_problems.csv: your partner's original assignment manifest.
- data/problem_descriptions/: your original 12 HTML descriptions.
- data/sample_tests/: your original sample input/output files.
- requirements_laptop.txt: notes that no external Python packages are required.

This is a replacement generator, not a recovered copy of the original Week 2
script. Python 3.10 or later is required.

## 1. Review before generation

Read prompt.txt and agree the prompt and generation settings with your partner.
The proposed defaults here are:

| Setting | Proposed value |
| --- | --- |
| API model | gpt-4o-mini |
| Temperature | 0.0 |
| Top-p | 1.0 |
| Maximum completion tokens | 8192 |
| Responses per problem | 1 |
| Automatic retries or repairs | None |

These defaults were chosen for this replacement script; they are not claimed to
match your partner's existing experiment. Set --temperature and
--max-output-tokens as needed before the first generation, and keep the agreed
settings fixed. Temperature zero does not guarantee identical repeated outputs.
The returned model identifier, full messages, settings, and input hashes are saved.

The original p00503 and p00893 descriptions use externally hosted images.
p00893 includes an important grammar diagram. The generator attaches the original
image URLs to GPT's request rather than silently omitting the diagrams. The API
must be able to retrieve these URLs. Review how your partner supplied this
information to Qwen, which is a text model: document any input differences, or
prepare an agreed text rendering for both generators before the comparison.
If an image cannot be retrieved, stop and resolve the input; do not silently
delete a diagram or swap out the assigned problem.

The existing PASS entries and human hashes in the CSV refer to the selected
human submissions. They do not validate the AI solutions.

## 2. Open this folder in Terminal on your Mac

Unzip Nana_Task2A.zip. In Terminal, type cd followed by a space, drag the
Nana_Task2A folder into the Terminal window, and press Enter.

Check Python:

    python3 --version

It should report Python 3.10 or later. No pip install is needed for this script.
An optional virtual environment can be created with:

    python3 -m venv .venv
    source .venv/bin/activate

## 3. Create an API key and enable API billing

Create a key in your own OpenAI API Platform account:
https://platform.openai.com/api-keys

Check your API billing/credits:
https://platform.openai.com/settings/organization/billing/overview

In the same Terminal window, set the key. Replace the placeholder:

    export OPENAI_API_KEY="YOUR_KEY_HERE"

Do not share the key, add it to this script, or commit it to GitHub.
An export applies to the current Terminal session. If you close it, set it again.

Official setup guidance:
https://developers.openai.com/api/docs/quickstart

## 4. Check the inputs without calling the API

    python3 generate_ai_code.py --dry-run

Expected: all 12 assignment IDs are verified, their data paths exist, and the
proposed settings are printed. This command makes no API calls and generates no
solutions. It does not test the API key or whether remote images are accessible.

## 5. Generate one real solution first

The following starts with the prime-factorization problem:

    python3 generate_ai_code.py --problem p02467

This makes a real, billed API request. The response is appended to ai_gpt.jsonl.
If you changed the agreed settings, supply the same flags here and in step 6.

It is saved as an original research sample. Keep it even if its code later fails
tests; do not improve, regenerate, or repair it based on test feedback unless
that is an explicitly documented part of your agreed protocol.

## 6. Generate the remaining assigned solutions

    python3 generate_ai_code.py

The script skips problem IDs already saved under the same prompt and settings,
so the first p02467 solution is not requested again. It appends the remaining
11 responses, producing 12 total records. If prompt/input/settings differ from
those saved previously, it stops rather than silently mixing runs.

Output order may differ from the CSV if you generate p02467 first. Match samples
by problem_id, not row position. Record counts and original IDs are preserved.

The API model is never automatically replaced. If your account cannot access
GPT-4o-mini, resolve it with your partner before changing the planned generator.
OpenAI currently marks this model deprecated with an announced shutdown date
of January 14, 2027; check the official model/deprecation pages before a later run.
https://developers.openai.com/api/docs/models/gpt-4o-mini
https://developers.openai.com/api/docs/deprecations

## 7. Save and share the output

Task 2A's main output is ai_gpt.jsonl. Each line is a JSON record containing:

- problem_id, language, label=machine, generator, returned model, timestamp;
- extracted code and the complete untouched raw response;
- prompt, multimodal messages, settings, token usage, request/input hashes;
- finish_reason, generation_status, syntax_check;
- validation_status=NOT_RUN.

Only an enclosing Markdown code fence is removed from code; raw_response always
preserves the original response. Syntax checks only parse Python; they do not
execute the code and are not functionality checks. A truncated, refused, empty,
or invalid-syntax response remains a recorded outcome requiring review.

Share the agreed prompt/settings and ai_gpt.jsonl with your partner through the
shared repository. This JSONL schema is documented here; the unavailable original
checking script may need an adapter. Do not claim compatibility before inspecting it.
Do not share or commit the API key.

## What happens after Task 2A

Your next stage is sample testing on RC using an agreed isolated execution
environment and fixed timeouts. This generator does not implement a sandbox.
Do not execute generated solutions directly on the RC login node.
Record PASS, FAIL, or TIMEOUT against the supplied expected output.
Passing these samples does not prove full correctness.

For the paired dataset you will also need the actual matching human solution
code and your partner's assigned 12 Qwen records. Neither is included here.
Keep his separate 20-problem pilot distinct from this original 24-problem run.

## If a request fails

- Authentication error: check the API key in this terminal.
- Quota/billing error: check your API billing and credit balance.
- Model access error: keep the selected model unchanged until the team agrees.
- Image error: retrieve/clarify the original diagram; do not omit it silently.
- Timeout/connection error: the server may have processed the request; check
  API usage before choosing whether to run again.
- Existing output mismatch: preserve that file and use a new --out filename
  for a separately documented run.
- Lock file remains after forced termination: first confirm no generator is
  running, then remove the corresponding .lock file.

## Local verification of this package

The supplied 12 IDs and sample paths were checked locally, and the generator's
dry run and output-handling logic were tested without making paid API requests.
No GPT solutions were generated or functionally tested while preparing the kit.
