#!/usr/bin/env python3
"""Prepare the documented 24-problem Task 3 inputs without running any solutions."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

GPT = 'p01939 p00577 p00242 p03943 p01413 p00893 p00406 p03971 p00503 p03653 p02467 p03959'.split()
QWEN = 'p02787 p03141 p01362 p01769 p02880 p01733 p02459 p03255 p00087 p01968 p02359 p01021'.split()


def records(data):
    rows = [json.loads(s) for s in data.decode('utf-8-sig').splitlines() if s.strip()]
    result = {}
    for r in rows:
        pid = r['problem_id']
        if pid in result or not isinstance(r.get('code'), str) or not r['code'].strip():
            raise ValueError('Duplicate ID or missing code: ' + str(pid))
        result[pid] = r
    return result


def prepare(repo, pilot):
    human = records((repo / 'data/human_code.jsonl').read_bytes())
    gpt_bytes = (repo / 'Nana_Task2A/ai_gpt.jsonl').read_bytes()
    qwen_bytes = (repo / 'Nana_Task2A/ai_qwen.jsonl').read_bytes()
    gpt, qwen = records(gpt_bytes), records(qwen_bytes)
    if set(gpt) != set(GPT) or set(qwen) != set(QWEN):
        raise ValueError('AI problem IDs differ from the documented original 12/12 split.')
    for pid in GPT + QWEN:
        h = human[pid]
        if h.get('label') != 'human' or h.get('language') != 'Python':
            raise ValueError('Unexpected human label or language: ' + pid)
        actual = hashlib.sha256(h['code'].encode()).hexdigest()
        if actual != h.get('source_sha256'):
            raise ValueError('Human source hash mismatch: ' + pid)
        if pid in qwen and qwen[pid].get('submission_id') != h.get('submission_id'):
            raise ValueError('Qwen/human submission mismatch: ' + pid)
    outputs = {
        pilot / 'pilot_human.jsonl': ''.join(json.dumps(human[p], ensure_ascii=False) + '\n' for p in GPT + QWEN).encode(),
        pilot / 'ai_gpt.jsonl': gpt_bytes,
        pilot / 'ai_qwen.jsonl': qwen_bytes,
    }
    # Read only named entries; do not extract arbitrary ZIP paths.
    with zipfile.ZipFile(repo / 'data/week1_human_dataset_complete.zip') as archive:
        for pid in GPT + QWEN:
            for name in ('input.txt', 'output.txt'):
                member = 'week1_human_dataset_complete/data/sample_tests/' + pid + '/' + name
                outputs[pilot / 'tests' / pid / name] = archive.read(member)
    # Verify Nana's existing tests match the common Week 1 tests.
    for pid in GPT:
        for name in ('input.txt', 'output.txt'):
            old = repo / 'Nana_Task2A/data/sample_tests' / pid / name
            if old.read_bytes() != outputs[pilot / 'tests' / pid / name]:
                raise ValueError('Conflicting sample test: ' + pid + '/' + name)
    # Detect every conflict before writing anything. Re-running with identical inputs is OK.
    for dest, data in outputs.items():
        if dest.exists() and dest.read_bytes() != data:
            raise ValueError('Existing file differs; not replacing it: ' + str(dest))
    for dest, data in outputs.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            with dest.open('xb') as f:
                f.write(data)
    print('Prepared 24 human solutions, 12 GPT solutions, 12 Qwen solutions, and 24 sample input/output pairs.')
    print('Original AI files were copied byte for byte. No solution code was executed.')
    print('Next: cd pilot, then python3 check_function.py tests --dry-run')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        prepare(args.repo.resolve(), args.repo.resolve() / 'pilot')
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        parser.exit(2, 'SETUP ERROR: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
