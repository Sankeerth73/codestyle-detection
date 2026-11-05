#!/usr/bin/env python3
"""Stage an unchanged GPT main-dataset pair for the existing RC pilot checker.

Only extracts one supplied sample input/output pair and copies one human and
one previously generated GPT record. It NEVER executes candidate code.

Place in codestyle-detection/scripts/prepare_main_validation.py, then run from
repo root: python3 scripts/prepare_main_validation.py --problem p00036
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_ARCHIVE = ROOT / 'data/week1_human_dataset_complete.zip'
HUMAN = ROOT / 'data/human_code.jsonl'
AI = ROOT / 'data/generated/ai_gpt_main.jsonl'
MANIFEST = ROOT / 'data/partitions/ai_generation_manifest_150.csv'
PREFIX = 'week1_human_dataset_complete/data/sample_tests/'


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def records(path):
    if not path.is_file():
        raise ValueError(f'Missing input file: {path}')
    found = {}
    for line_no, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            continue
        obj = json.loads(line)
        pid = obj.get('problem_id')
        if not isinstance(pid, str) or not re.fullmatch(r'p\d{5}', pid):
            raise ValueError(f'Invalid problem ID in {path}:{line_no}')
        if pid in found:
            raise ValueError(f'Duplicate problem ID in {path}: {pid}')
        found[pid] = obj
    return found


def ensure_unchanged(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f'File exists with different contents; not overwriting: {path}')
        return 'unchanged'
    with path.open('xb') as fh:
        fh.write(content)
    return 'created'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--problem', default='p00036', help='Selected GPT main problem ID')
    p.add_argument('--ai-file', type=Path, default=AI)
    p.add_argument('--out-dir', type=Path, default=None)
    args = p.parse_args()
    pid = args.problem
    if not re.fullmatch(r'p\d{5}', pid):
        p.error('Expected problem ID like p00036')

    with MANIFEST.open(encoding='utf-8-sig', newline='') as fh:
        rows = {r['problem_id']: r for r in csv.DictReader(fh)}
    m = rows.get(pid)
    if not m or m.get('assigned_model') != 'gpt-4o-mini' or m.get('pilot_used') != 'no':
        raise ValueError(f'{pid} is not a non-pilot GPT assignment in the frozen manifest')

    humans = records(HUMAN)
    ais = records(args.ai_file)
    if pid not in humans or pid not in ais:
        raise ValueError(f'Missing {pid} from human dataset or generated AI output')
    human, ai = humans[pid], ais[pid]
    if human.get('label') != 'human' or ai.get('label') != 'machine':
        raise ValueError('Incorrect human/AI label')
    if ai.get('generator') != 'gpt-4o-mini':
        raise ValueError('Unexpected generator')
    if ai.get('partition') != m['partition']:
        raise ValueError('Generated output partition differs from frozen manifest')
    settings = ai.get('settings')
    if not isinstance(settings, dict) or settings.get('model') != 'gpt-4o-mini' or settings.get('temperature') != 0.2 or settings.get('max_completion_tokens') != 8192:
        raise ValueError('Unexpected generation model/temperature/token limit; stop for review')
    if ai.get('generation_status') != 'GENERATED' or not isinstance(ai.get('code'), str) or not ai['code'].strip():
        raise ValueError('Generated record is missing complete code; preserve it and review')
    if human.get('source_sha256') != sha256(human['code'].encode('utf-8')):
        raise ValueError('Human code SHA-256 does not match the recorded hash')
    if m.get('submission_id') and m['submission_id'] != human.get('submission_id'):
        raise ValueError('Manifest and human submission IDs do not match')

    files = {}
    with zipfile.ZipFile(SAMPLE_ARCHIVE) as archive:
        for suffix in ('input.txt', 'output.txt'):
            member = PREFIX + pid + '/' + suffix
            try:
                files[suffix] = archive.read(member)
            except KeyError:
                raise ValueError(f'Missing sample test archive entry: {member}') from None

    out = args.out_dir or ROOT / 'data' / 'validation_inputs' / pid
    out = out.resolve()
    if not out.is_relative_to(ROOT.resolve()):
        raise ValueError('Output must remain inside repository')
    inputs = {
        out / 'human.jsonl': (json.dumps(human, ensure_ascii=False) + '\n').encode('utf-8'),
        out / 'ai.jsonl': (json.dumps(ai, ensure_ascii=False) + '\n').encode('utf-8'),
        out / 'tests' / pid / 'input.txt': files['input.txt'],
        out / 'tests' / pid / 'output.txt': files['output.txt'],
    }
    for path, contents in inputs.items():
        print(ensure_unchanged(path, contents), path.relative_to(ROOT))
    print(f'Prepared {pid} ({m["partition"]}) with original human and GPT code; no candidate executed.')
    print('Sample input SHA256:', sha256(files['input.txt']))
    print('Sample output SHA256:', sha256(files['output.txt']))
    print('Next: run pilot/check_function.py tests with --expected-pairs 1 --dry-run.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, json.JSONDecodeError, zipfile.BadZipFile) as ex:
        print('PREPARATION ERROR:', ex, file=sys.stderr)
        sys.exit(1)
