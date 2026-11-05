#!/usr/bin/env python3
"""Generate the 63 NEW GPT-4o-mini samples in the frozen CodeNet manifest.

Place this script at codestyle-detection/scripts/generate_gpt_main.py.

By default, this is a dry run; actual paid requests require --execute.
No generated code is executed, repaired, retried automatically, or discarded.
"""

import argparse
import ast
import csv
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODEL = "gpt-4o-mini"
ENDPOINT = "https://api.openai.com/v1/chat/completions"
MANIFEST = ROOT / "data/partitions/ai_generation_manifest_150.csv"
PROMPT = ROOT / "Nana_Task2A/prompt.txt"
DEFAULT_OUT = "data/generated/ai_gpt_main.jsonl"
SAMPLE_TEST_ZIP = ROOT / "data/week1_human_dataset_complete.zip"
SAMPLE_TEST_ZIP_PREFIX = "week1_human_dataset_complete/"
SETTINGS = {
    "model": MODEL,
    "temperature": 0.2,
    "top_p": 1.0,
    "max_completion_tokens": 8192,
    "n": 1,
}
# Documented research-method exceptions for inaccessible illustrative figures.
# These images only depict examples already completely specified in the HTML.
# Only the explicitly listed problem's request hash changes when an exception
# is added; earlier generated records remain unchanged and can be resumed.
REVIEWED_TEXT_EQUIVALENT_IMAGES = {
    "p00445": (
        "The one figure illustrates the string JOIOIOI. As the original "
        "problem statement already specifies, it contains one JOI and two "
        "IOI occurrences. The external illustration is not attached because "
        "its source URL could not be downloaded. No requirements are omitted."
    ),
    "p00729": (
        "The single figure visually depicts the usage example fully stated "
        "in the original problem HTML: for student 1 and the query from "
        "13:00 to 14:30, at least one PC is in use from 13:00 through 13:45 "
        "(45 minutes), then from 14:20 through 14:30 (10 minutes), for a "
        "total of 55 minutes. Overlapping PC sessions are counted only once. "
        "The original external illustration is not attached because its "
        "source URL could not be downloaded. No requirements are omitted."
    ),
    "p02024": (
        "The single figure illustrates one possible route for input example 1 "
        "(H=4, W=5, S=2, T=3), for which the original HTML already gives "
        "the expected output Yes. It is only an illustration of the route; "
        "the original Japanese statement fully specifies the rectangular grid, "
        "four-direction movement, no repeated cells, input, constraints, "
        "and outputs, including example 2 (3 3 1 2 -> No). The original "
        "external figure is not attached because its URL could not be "
        "downloaded. No problem requirements are omitted."
    ),
}

REQUIRED_COLUMNS = {
    "problem_id", "partition", "pilot_used", "assigned_model", "generator_group",
    "ai_generation_status", "description_path", "sample_input_path",
    "sample_output_path", "description_contains_images",
}


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def project_path(relative):
    if not relative or Path(relative).is_absolute():
        raise ValueError(f"Expected a project-relative path, got {relative!r}")
    result = (ROOT / relative).resolve()
    if not result.is_relative_to(ROOT.resolve()):
        raise ValueError(f"Path escapes project folder: {relative}")
    return result


class ProblemImages(HTMLParser):
    """Identify the original image URLs, including AOJ and AtCoder diagrams."""

    def __init__(self):
        super().__init__()
        self.urls = []
        self.unsupported = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "img":
            return
        props = dict(attrs)
        src = (props.get("src") or "").strip()
        if not src:
            self.unsupported.append("<img> with missing src")
        elif src.startswith("https://") or src.startswith("http://"):
            # Ignore only recognizable attribution/license badges, not diagrams.
            label = (props.get("alt") or "").lower()
            if not any(token in label for token in ("creative commons", "cc by-sa")):
                if src not in self.urls:
                    self.urls.append(src)
        else:
            self.unsupported.append(src)


def sample_exists(relative, archive_names):
    if project_path(relative).is_file():
        return True
    return SAMPLE_TEST_ZIP_PREFIX + relative in archive_names


def prepare():
    if not MANIFEST.is_file():
        raise ValueError("Missing manifest: " + str(MANIFEST))
    if not PROMPT.is_file():
        raise ValueError("Missing original pilot prompt: " + str(PROMPT))
    template = PROMPT.read_text(encoding="utf-8").strip()
    if not template:
        raise ValueError("Original pilot prompt is empty")

    with MANIFEST.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames or [])
        if missing:
            raise ValueError("Manifest missing columns: " + ", ".join(sorted(missing)))
        rows = list(reader)
    if len(rows) != 150 or len({r["problem_id"] for r in rows}) != 150:
        raise ValueError("Expected exactly 150 unique problem IDs in the frozen manifest")

    # The original manifest assigns 75 GPT problems, 12 of which were pilot samples.
    gpt_rows = [r for r in rows if r["assigned_model"] == MODEL]
    new_rows = [r for r in gpt_rows if r["pilot_used"] == "no"]
    if len(gpt_rows) != 75 or len(new_rows) != 63:
        raise ValueError("Expected 75 total GPT assignments and 63 non-pilot GPT assignments")
    if sum(r["partition"] == "evaluation" for r in new_rows) != 50 or sum(
        r["partition"] == "additional_calibration" for r in new_rows
    ) != 13:
        raise ValueError("Expected 50 GPT evaluation and 13 additional-calibration problems")
    if any(r["ai_generation_status"] != "NOT_GENERATED" for r in new_rows):
        raise ValueError("Some non-pilot GPT rows are not NOT_GENERATED; reconcile manifest first")

    archive_names = set()
    if SAMPLE_TEST_ZIP.is_file():
        with zipfile.ZipFile(SAMPLE_TEST_ZIP) as zf:
            archive_names = set(zf.namelist())
    prepared = []
    for row in new_rows:
        pid = row["problem_id"]
        html_path = project_path(row["description_path"])
        if not html_path.is_file():
            raise ValueError(f"Missing HTML for {pid}: {html_path}")
        html = html_path.read_text(encoding="utf-8")
        if not html.strip():
            raise ValueError("Empty HTML for " + pid)
        for field in ("sample_input_path", "sample_output_path"):
            if not sample_exists(row[field], archive_names):
                raise ValueError(
                    f"Missing {field} for {pid}: {row[field]} "
                    "(checked both data/sample_tests and the nested Week 1 ZIP)"
                )
        parser = ProblemImages()
        parser.feed(html)
        if parser.unsupported:
            raise ValueError(f"Unresolved/relative images for {pid}: {parser.unsupported}")
        flag = row["description_contains_images"].strip().lower() == "yes"
        if flag != bool(parser.urls):
            raise ValueError(
                f"Image manifest flag mismatch for {pid}: "
                f"manifest={flag}, extracted={len(parser.urls)}; inspect before running"
            )
        prompt = (
            template + "\n\nProblem ID: " + pid
            + "\n\nBEGIN ORIGINAL PROBLEM HTML\n" + html
            + "\nEND ORIGINAL PROBLEM HTML"
        )
        if pid in REVIEWED_TEXT_EQUIVALENT_IMAGES:
            prompt += (
                "\n\nMANUALLY REVIEWED FIGURE TEXT EQUIVALENT:\n"
                + REVIEWED_TEXT_EQUIVALENT_IMAGES[pid]
            )
        content = [{"type": "text", "text": prompt}]
        for url in ([] if pid in REVIEWED_TEXT_EQUIVALENT_IMAGES else parser.urls):
            content.extend([
                {"type": "text", "text": "Problem illustration from: " + url},
                {"type": "image_url", "image_url": {"url": url, "detail": "high"}},
            ])
        messages = [{"role": "user", "content": content}]
        canonical = json.dumps(
            {"messages": messages, "settings": SETTINGS},
            ensure_ascii=False, sort_keys=True,
        )
        prepared.append({
            "problem_id": pid, "partition": row["partition"],
            "prompt": prompt, "messages": messages,
            "settings": SETTINGS, "image_urls": parser.urls,
            "image_delivery": (
                "reviewed_text_equivalent" if pid in REVIEWED_TEXT_EQUIVALENT_IMAGES
                else "original_url_attachments" if parser.urls else "none"
            ),
            "description_sha256": sha256(html),
            "request_sha256": sha256(canonical),
        })
    return prepared


def load_previous(path, prepared):
    allowed = {x["problem_id"]: x for x in prepared}
    existing = {}
    if not path.exists():
        return existing
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                pid = item["problem_id"]
                if pid not in allowed or pid in existing:
                    raise ValueError("Unknown or duplicate GPT non-pilot ID")
                if item.get("generator") != MODEL:
                    raise ValueError("Unexpected model")
                if item.get("request_sha256") != allowed[pid]["request_sha256"]:
                    raise ValueError("Prompt, original HTML, model settings, or images changed")
                existing[pid] = item
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(
                    f"Invalid existing output at line {line_no}: {exc}. "
                    "Preserve it and resolve the mismatch, or use a new output filename."
                ) from exc
    return existing


def extract_code(raw):
    fence = re.fullmatch(
        r"\s*\x60{3}(?:python3?|py)?[ \t]*\r?\n(.*?)\r?\n\x60{3}\s*",
        raw, flags=re.DOTALL | re.IGNORECASE,
    )
    if fence:
        return fence.group(1) + "\n", "removed_outer_markdown_fence"
    return raw, "unchanged"


def api_request(item, api_key):
    request = Request(
        ENDPOINT,
        data=json.dumps(dict(item["settings"], messages=item["messages"]),
                        ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=180) as response:
            return json.load(response)
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"API HTTP {exc.code}: {body.replace(api_key, '[REDACTED]')[:1200]}") from None
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(
            "Network error or timeout (not automatically retried). The request may "
            "have been processed; check API usage before retrying. "
            + str(exc).replace(api_key, "[REDACTED]")
        ) from None


def make_record(item, response):
    choices = response.get("choices") or []
    choice = choices[0] if choices else {}
    raw = (choice.get("message") or {}).get("content") or ""
    code, extraction = extract_code(raw)
    finish = choice.get("finish_reason")
    status = "GENERATED" if finish == "stop" and raw else "REVIEW_REQUIRED"
    try:
        if not code.strip():
            raise SyntaxError("Empty code")
        ast.parse(code)
        syntax = "PASS"
    except SyntaxError as exc:
        syntax = "FAIL: " + str(exc)
    return {
        "schema_version": 1, "problem_id": item["problem_id"],
        "partition": item["partition"],
        "language": "Python", "label": "machine", "generator": MODEL,
        "model_returned": response.get("model"),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "code": code, "raw_response": raw, "extraction": extraction,
        "generation_status": status, "syntax_check": syntax,
        "validation_status": "NOT_RUN", "finish_reason": finish,
        "response_id": response.get("id"), "usage": response.get("usage"),
        "prompt": item["prompt"], "messages": item["messages"],
        "settings": item["settings"], "image_urls": item["image_urls"],
        "image_delivery": item["image_delivery"],
        "description_sha256": item["description_sha256"],
        "request_sha256": item["request_sha256"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true",
                        help="Make real billed API requests (otherwise dry-run only)")
    parser.add_argument("--problem", help="Run/check just one non-pilot GPT problem ID")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--text-only", action="store_true",
                           help="Select only the 44 problems without images")
    selection.add_argument("--images-only", action="store_true",
                           help="Select only the 19 image-based problems")
    parser.add_argument("--allow-images", action="store_true",
                        help="Explicitly allow billed image requests after review")
    parser.add_argument("--limit", type=int, default=None,
                        help="Generate up to this many new problems in the selected batch")
    parser.add_argument("--out", default=DEFAULT_OUT,
                        help="Project-relative output JSONL; default: " + DEFAULT_OUT)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be a positive integer")

    prepared = prepare()
    by_id = {x["problem_id"]: x for x in prepared}
    if args.problem and args.problem not in by_id:
        parser.error("Problem is not among the 63 frozen non-pilot GPT assignments")
    output = project_path(args.out)
    previous = load_previous(output, prepared)
    selected = [r for r in prepared if not args.problem or r["problem_id"] == args.problem]
    if args.text_only:
        selected = [r for r in selected if not r["image_urls"]]
    elif args.images_only:
        selected = [r for r in selected if r["image_urls"]]
    if not selected:
        parser.error("No problems matched the specified filters")
    pending = [r for r in selected if r["problem_id"] not in previous]
    if args.limit is not None:
        pending = pending[:args.limit]

    image_count = sum(bool(r["image_urls"]) for r in prepared)
    print("Manifest verified: 150 unique problems; 63 NEW GPT problems (13 calibration + 50 evaluation).")
    print(f"Prepared: {63 - image_count} text-only and {image_count} image-based; pilot excluded.")
    print("Model settings:", json.dumps(SETTINGS, ensure_ascii=False))
    print("Original prompt template:", PROMPT.relative_to(ROOT))
    print("Previously saved and provenance-verified:", len(previous))
    reviewed = [r["problem_id"] for r in selected
                if r["image_delivery"] == "reviewed_text_equivalent"]
    if reviewed:
        print("Reviewed text-equivalent image exceptions:", ", ".join(reviewed))
    print("Selected for this command:", len(selected), "| pending after limit:", len(pending))
    if any(r["image_urls"] for r in pending):
        print("Selected image problems:", ", ".join(
            r["problem_id"] for r in pending if r["image_urls"]
        ))
        print("Original image URLs are attached except for explicitly reviewed "
              "text-equivalent exceptions; Qwen input equivalence remains to be checked.")
    for item in selected:
        print("  ", item["problem_id"], item["partition"],
              "saved" if item["problem_id"] in previous else "pending",
              f"images={len(item['image_urls'])}")
    if not args.execute:
        print("DRY RUN ONLY: no API requests, charges, or output writes.")
        return 0
    if not pending:
        print("No new requests needed; output already contains selected problems.")
        return 0
    if any(r["image_urls"] for r in pending) and not args.allow_images:
        raise ValueError(
            "Image-based problems selected. For now, use --text-only; "
            "after reviewing diagram handling, rerun with --images-only --allow-images."
        )
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "YOUR_KEY_HERE":
        raise ValueError("Set the OPENAI_API_KEY environment variable locally; never commit it")
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name(output.name + ".lock")
    try:
        with lock.open("x", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except FileExistsError:
        raise ValueError(f"Existing lock: {lock}. Confirm no other run is active before removing it")
    try:
        previous = load_previous(output, prepared)
        for item in pending:
            pid = item["problem_id"]
            if pid in previous:
                raise ValueError(f"Output changed since preparation; stop before duplicate: {pid}")
            print("Requesting", pid, "...", flush=True)
            response = api_request(item, api_key)
            record = make_record(item, response)
            with output.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            previous[pid] = record
            print("Saved", pid, ":", record["generation_status"],
                  "; syntax", record["syntax_check"],
                  "; functional validation NOT_RUN", flush=True)
        print(f"Done: {len(previous)}/63 GPT non-pilot records in {output.relative_to(ROOT)}")
        return 0
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)
