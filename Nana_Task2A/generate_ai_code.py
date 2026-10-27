#!/usr/bin/env python3
"""Generate Nana's 12 GPT-4o-mini samples. Does not execute generated code."""
import argparse
import ast
import csv
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
EXPECTED_IDS = (
    "p01939", "p00577", "p00242", "p03943", "p01413", "p00893",
    "p00406", "p03971", "p00503", "p03653", "p02467", "p03959",
)
ENDPOINT = "https://api.openai.com/v1/chat/completions"
MODEL = "gpt-4o-mini"


def sha256(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get("src", "")
        # Original problem diagrams, excluding the Creative Commons badge.
        if tag == "img" and src.startswith(
            "https://judgeapi.u-aizu.ac.jp/resources/images/"
        ) and src not in self.urls:
            self.urls.append(src)


def project_path(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Manifest path is outside the project folder.")
    return path


def prepare(args):
    with (ROOT / "nana_12_problems.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    ids = [r["problem_id"] for r in rows]
    if len(ids) != 12 or len(set(ids)) != 12 or set(ids) != set(EXPECTED_IDS):
        raise ValueError("The manifest must contain exactly Nana's 12 assigned IDs.")
    if any(r.get("generator") != "GPT-4o-mini" for r in rows):
        raise ValueError("Unexpected generator in assignment manifest.")
    prompt_template = (ROOT / "prompt.txt").read_text(encoding="utf-8").strip()
    settings = {
        "model": MODEL,
        "temperature": args.temperature,
        "top_p": 1.0,
        "max_completion_tokens": args.max_output_tokens,
        "n": 1,
    }
    prepared = []
    for row in rows:
        pid = row["problem_id"]
        html = project_path(row["description_path"]).read_text(encoding="utf-8")
        if not html.strip():
            raise ValueError("Empty problem description: " + pid)
        # Tests are checked for presence but are never executed by this program.
        for key in ("sample_input_path", "sample_output_path"):
            if not project_path(row[key]).is_file():
                raise ValueError("Missing sample file: " + row[key])
        parser = Images()
        parser.feed(html)
        prompt = (
            prompt_template + "\n\nProblem ID: " + pid
            + "\n\nBEGIN ORIGINAL PROBLEM HTML\n" + html
            + "\nEND ORIGINAL PROBLEM HTML"
        )
        content = [{"type": "text", "text": prompt}]
        for url in parser.urls:
            content.extend([
                {"type": "text", "text": "Problem illustration from: " + url},
                {"type": "image_url", "image_url": {"url": url, "detail": "high"}},
            ])
        messages = [{"role": "user", "content": content}]
        canonical = json.dumps(
            {"messages": messages, "settings": settings},
            ensure_ascii=False, sort_keys=True,
        )
        prepared.append({
            "problem_id": pid, "prompt": prompt, "messages": messages,
            "settings": settings, "image_urls": parser.urls,
            "description_sha256": sha256(html),
            "request_sha256": sha256(canonical),
        })
    return prepared


def load_previous(path):
    result = {}
    if not path.exists():
        return result
    with path.open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                pid = row["problem_id"]
                if pid not in EXPECTED_IDS or pid in result:
                    raise ValueError("unknown or duplicate problem ID")
                if not row.get("request_sha256"):
                    raise ValueError("missing request provenance")
                result[pid] = row
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(
                    f"Invalid output at line {line_number}: {exc}. "
                    "Preserve it and use a different --out filename."
                ) from exc
    return result


def extract_code(raw):
    # Remove only one enclosing Markdown fence; preserve the raw response too.
    match = re.fullmatch(
        r"\s*\x60{3}(?:python3?|py)?[ \t]*\r?\n(.*?)\r?\n\x60{3}\s*",
        raw, flags=re.DOTALL | re.IGNORECASE,
    )
    if match:
        return match.group(1) + "\n", "removed_outer_markdown_fence"
    return raw, "unchanged"


def request_completion(item, api_key):
    body = dict(item["settings"], messages=item["messages"])
    request = Request(
        ENDPOINT, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=180) as response:
            return json.load(response)
    except HTTPError as exc:
        message = exc.read().decode("utf-8", errors="replace")
        message = message.replace(api_key, "[REDACTED]")[:1500]
        raise RuntimeError(f"API HTTP {exc.code}: {message}") from None
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(
            "Connection failed or timed out; no automatic retry was made. "
            "The server may still have processed the request. Check API usage "
            "before choosing whether to run again. " + str(exc).replace(api_key, "[REDACTED]")
        ) from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="Check inputs and print settings; no API call.")
    parser.add_argument("--problem", choices=EXPECTED_IDS,
                        help="Generate only one assigned problem.")
    parser.add_argument("--out", default="ai_gpt.jsonl")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-output-tokens", type=int, default=8192)
    args = parser.parse_args()
    if not 0 <= args.temperature <= 2:
        parser.error("--temperature must be between 0 and 2.")
    if not 1 <= args.max_output_tokens <= 16384:
        parser.error("--max-output-tokens must be between 1 and 16384.")
    prepared = prepare(args)
    selected = [r for r in prepared if not args.problem or r["problem_id"] == args.problem]
    out = project_path(args.out)
    previous = load_previous(out)
    # Refuse mixed prompts/settings even when generating only one new sample.
    by_id = {r["problem_id"]: r for r in prepared}
    for pid, old in previous.items():
        if old["request_sha256"] != by_id[pid]["request_sha256"]:
            raise ValueError(
                "Existing output uses a different prompt/input/settings for "
                + pid + ". Preserve that run and choose a new --out filename."
            )
    print("Verified all 12 assigned problems and their sample file paths.")
    print("Settings:", json.dumps(prepared[0]["settings"]))
    print("Uses original HTML; attaches referenced problem images for p00503/p00893.")
    print("Settings and prompt are proposed defaults; review them with your partner.")
    for item in selected:
        state = "already saved" if item["problem_id"] in previous else "ready"
        print(f"  {item['problem_id']}: {state}; {len(item['image_urls'])} image(s)")
    if args.dry_run:
        print("Dry run complete. No API calls and no solutions generated.")
        return 0
    pending = [r for r in selected if r["problem_id"] not in previous]
    if not pending:
        print("Selected solutions are already saved. Nothing to request.")
        return 0
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "YOUR_KEY_HERE":
        raise ValueError("Set OPENAI_API_KEY in this terminal, then run again.")
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.with_name(out.name + ".lock")
    try:
        with lock.open("x", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except FileExistsError:
        raise ValueError("Another run may be using this output: " + str(lock)) from None
    try:
        # Re-check after acquiring the lock to avoid concurrent duplicate requests.
        previous = load_previous(out)
        for item in pending:
            pid = item["problem_id"]
            if pid in previous:
                raise ValueError("Output changed during startup. Rerun to inspect it.")
            print("Requesting", pid, "...", flush=True)
            response = request_completion(item, api_key)
            choice = response.get("choices", [{}])[0]
            raw = choice.get("message", {}).get("content") or ""
            code, extraction = extract_code(raw)
            finish = choice.get("finish_reason")
            status = "GENERATED" if finish == "stop" and raw else "REVIEW_REQUIRED"
            try:
                if not code.strip():
                    raise SyntaxError("Empty response")
                ast.parse(code)
                syntax = "PASS"
            except (SyntaxError, ValueError) as exc:
                syntax = "FAIL: " + str(exc)
            record = {
                "schema_version": 1, "problem_id": pid,
                "language": "Python", "label": "machine", "generator": MODEL,
                "model_returned": response.get("model"),
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "code": code, "raw_response": raw, "extraction": extraction,
                "generation_status": status, "syntax_check": syntax,
                "validation_status": "NOT_RUN", "finish_reason": finish,
                "response_id": response.get("id"), "usage": response.get("usage"),
                "prompt": item["prompt"], "messages": item["messages"],
                "settings": item["settings"], "image_urls": item["image_urls"],
                "description_sha256": item["description_sha256"],
                "request_sha256": item["request_sha256"],
            }
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            previous[pid] = record
            print(f"Saved {pid}: {status}; syntax {syntax}. Functionality not tested.")
        print(f"Saved {len(previous)}/12 records in {out.name}.")
        print("Keep original outputs unchanged. Run functionality checks on RC later.")
        return 0
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError, json.JSONDecodeError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)
