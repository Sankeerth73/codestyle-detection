#!/usr/bin/env python3
"""Stage the 19 existing image-based GPT-4o-mini solutions for safe RC validation.

Does not execute any candidate code, regenerate AI text, or overwrite changed files.
Run from codestyle-detection repository: python3 scripts/prepare_gpt_image_batch.py
"""
import csv
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/partitions/ai_generation_manifest_150.csv'
HUMAN = ROOT / 'data/human_code.jsonl'
AI = ROOT / 'data/generated/ai_gpt_main.jsonl'
SAMPLES = ROOT / 'data/week1_human_dataset_complete.zip'
SAMPLE_PREFIX = 'week1_human_dataset_complete/data/sample_tests/'
DEST = ROOT / 'data/validation_batches/main_gpt_images19'


def records(path):
    result = {}
    with path.open(encoding='utf-8-sig') as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            obj = json.loads(line)
            pid = obj['problem_id']
            if pid in result:
                raise ValueError(f'Duplicate problem {pid} in {path} (line {line_no})')
            result[pid] = obj
    return result


def sha(code):
    return hashlib.sha256(code.encode('utf-8')).hexdigest()


def save_unchanged(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError('Refusing to overwrite changed file: ' + str(path))
        return
    with path.open('xb') as fh:
        fh.write(content)


def main():
    for path in (MANIFEST, HUMAN, AI, SAMPLES):
        if not path.is_file():
            raise ValueError(f'Missing {path}; pull the latest files before staging')
    with MANIFEST.open(encoding='utf-8-sig', newline='') as f:
        mr = list(csv.DictReader(f))
    if len(mr) != 150 or len({r['problem_id'] for r in mr}) != 150:
        raise ValueError('Manifest does not have 150 unique problems')
    selected = {r['problem_id']: r for r in mr
                if r['assigned_model'] == 'gpt-4o-mini' and r['pilot_used'] == 'no'
                and r['description_contains_images'] == 'yes'}
    if len(selected) != 19:
        raise ValueError(f'Expected 19 image-based GPT assignments, found {len(selected)}')
    h = records(HUMAN)
    ai = records(AI)
    if len(ai) != 63:
        raise ValueError(f'Expected all 63 GPT outputs before image batch, found {len(ai)}')
    missing = set(selected).difference(ai)
    if missing:
        raise ValueError(f'{len(missing)} image-based solutions not yet available on Explorer: '
                         + ', '.join(sorted(missing)[:12]))
    lines_h, lines_ai, tests = [], [], {}
    with zipfile.ZipFile(SAMPLES) as z:
        for pid in sorted(selected):
            m = selected[pid]
            human, machine = h[pid], ai[pid]
            if human.get('label') != 'human' or human.get('submission_id') != m['human_submission_id']:
                raise ValueError(f'{pid}: human submission/label differs from frozen manifest')
            if sha(human['code']) != human['source_sha256'] or sha(human['code']) != m['human_source_sha256']:
                raise ValueError(f'{pid}: human code hash differs from manifest')
            if machine.get('label') != 'machine' or machine.get('generator') != 'gpt-4o-mini':
                raise ValueError(f'{pid}: unexpected generated label/model')
            if machine.get('partition') != m['partition'] or machine.get('generation_status') != 'GENERATED':
                raise ValueError(f'{pid}: partition/status is inconsistent')
            if not machine.get('image_urls'):
                raise ValueError(f'{pid}: image-based problem missing original image URL metadata')
            if not machine.get('request_sha256'):
                raise ValueError(f'{pid}: generation request hash missing')
            settings = machine.get('settings', {})
            if (settings.get('model') != 'gpt-4o-mini'
                    or settings.get('temperature') != 0.2
                    or settings.get('max_completion_tokens') != 8192):
                raise ValueError(f'{pid}: unexpected generation settings; stop for review')
            if not isinstance(machine.get('code'), str) or not machine['code'].strip():
                raise ValueError(f'{pid}: no complete generated code')
            for suffix in ('input.txt', 'output.txt'):
                src = SAMPLE_PREFIX + pid + '/' + suffix
                try:
                    tests[DEST / 'tests' / pid / suffix] = z.read(src)
                except KeyError:
                    raise ValueError(f'{pid}: missing test file {src}') from None
            lines_h.append(json.dumps(human, ensure_ascii=False))
            lines_ai.append(json.dumps(machine, ensure_ascii=False))
    output = {
        DEST / 'human.jsonl': ('\n'.join(lines_h) + '\n').encode('utf-8'),
        DEST / 'ai.jsonl': ('\n'.join(lines_ai) + '\n').encode('utf-8'),
        **tests,
    }
    # Refuse partial replacement of any existing file.
    for path, payload in output.items():
        if path.exists() and path.read_bytes() != payload:
            raise ValueError('Staged output already exists with different content: ' + str(path))
    for path, payload in output.items():
        save_unchanged(path, payload)
    print('Prepared 19 image-based GPT pairs: 19 human and 19 generated programs.')
    print('Test files: 19 sample input/output pairs.')
    print('Original AI file and previous text-only validation results unchanged.')
    print('Location: data/validation_batches/main_gpt_images19')
    print('Next: run scripts/validate_main.py tests with --expected-pairs 19 --dry-run.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, json.JSONDecodeError, zipfile.BadZipFile) as ex:
        print('BATCH PREPARATION ERROR:', ex, file=sys.stderr)
        sys.exit(1)
