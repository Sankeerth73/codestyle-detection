#!/usr/bin/env python3
"""Task 4: validate independent style edits and unchanged-code controls on RC."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
import signal
import subprocess
import sys

import check_function as task3
from task4_common import (BLACK_VERSION, EDIT_TYPES, PASS, Task4Error, black_module,
                          check_new_outputs, generate, load_originals, read_jsonl,
                          sha, write_jsonl)


def prepare(args):
    originals = load_originals(args.dataset, args.expected_pairs)
    summary = json.loads(args.task3_summary.read_text())
    old_results = read_jsonl(args.task3_results)
    if len({r['problem_id'] for r in old_results}) != len(old_results):
        raise Task4Error('Duplicate problem IDs in Task 3 validation results')
    kept_pairs = {r['problem_id']: r for r in old_results if r['kept']}
    if set(kept_pairs) != {r['problem_id'] for r in originals.values()}:
        raise Task4Error('pilot_set.jsonl does not match the retained Task 3 pairs')
    if summary['pairs_kept'] != len(kept_pairs) or summary['pairs_checked'] != len(old_results):
        raise Task4Error('Task 3 summary and validation log counts differ')
    samples = {}
    for sid, row in originals.items():
        pid = row['problem_id']
        previous = kept_pairs[pid]
        which = 'human' if row['label'] == 'human' else 'ai'
        if previous[which]['status'] not in PASS or previous[which + '_code_sha256'] != row['code_sha256']:
            raise Task4Error('Original code differs from passing Task 3 result: ' + sid)
        data = (args.tests / pid / 'input.txt').read_bytes()
        expected = (args.tests / pid / 'output.txt').read_bytes()
        if sha(data) != row['sample_input_sha256'] or sha(expected) != row['sample_output_sha256']:
            raise Task4Error('Sample test changed since Task 3: ' + pid)
        if sha(data) != previous['input_sha256'] or sha(expected) != previous['expected_output_sha256']:
            raise Task4Error('Sample test differs from Task 3 validation log: ' + pid)
        samples[sid] = {'input': data, 'expected': expected}
    black_module()
    candidates = read_jsonl(args.edited)
    actual = {}
    for row in candidates:
        key = row.get('sample_id')
        if not isinstance(key, str) or key in actual:
            raise Task4Error('Missing or duplicate edited sample ID')
        actual[key] = row
    # Recreate the deterministic edits in memory to check their provenance and
    # feature separation. This parses/formats source; it never executes it.
    planned = generate(originals, sha(args.dataset.read_bytes()))
    if set(actual) != {r['sample_id'] for r in planned}:
        raise Task4Error('Expected exactly three candidate records per retained original')
    for row in planned:
        if actual[row['sample_id']] != row:
            raise Task4Error('Candidate differs from its deterministic Task 4 transformation: ' + row['sample_id'])
    return originals, samples, candidates, summary


def execution(runner, code, sample):
    result = runner.run(code, sample['input'])
    stdout, stderr_bytes = result.pop('stdout'), result.pop('stderr')
    stderr = stderr_bytes.decode('utf-8', errors='replace')
    if re.search(r'(?m)^(FATAL|ERROR):', stderr):
        raise Task4Error('Container infrastructure error; no completed Task 4 output will be written. ' + stderr[:1000])
    if result['timed_out'] or result['returncode'] in (-signal.SIGXCPU, 128 + signal.SIGXCPU):
        status = 'TIMEOUT'
    elif result['output_limit_reached']:
        status = 'OUTPUT_LIMIT'
    elif result['returncode']:
        status = 'SYNTAX_ERROR' if any(x in stderr for x in ('SyntaxError:', 'IndentationError:', 'TabError:')) else 'RUNTIME_ERROR'
    else:
        status = task3.compare(stdout, sample['expected'])
    details = dict(result, status=status, stdout_sha256=sha(stdout), stderr=stderr[:4096],
                   stdout_preview=stdout[:1024].decode('utf-8', errors='replace'))
    return details, stdout


def validate(originals, samples, candidates, runner):
    by_original = {sid: {} for sid in originals}
    for row in candidates:
        by_original[row['original_sample_id']][row['edit_type']] = row
    controls, checks, kept = [], [], []
    for number, (sid, original) in enumerate(originals.items(), 1):
        sample = samples[sid]
        baseline, baseline_stdout = execution(runner, original['code'], sample)
        identity, identity_stdout = execution(runner, original['code'], sample)
        if baseline['status'] not in PASS:
            control_status = 'ORIGINAL_FAILED'
        elif identity['status'] not in PASS:
            control_status = 'IDENTITY_FAILED'
        elif baseline_stdout != identity_stdout:
            control_status = 'ORIGINAL_UNSTABLE'
        else:
            control_status = 'STABLE'
        controls.append({'original_sample_id': sid, 'problem_id': original['problem_id'],
                         'label': original['label'], 'control_status': control_status,
                         'code_sha256': original['code_sha256'],
                         'baseline': baseline, 'identity_rerun': identity,
                         'stdout_identical': baseline_stdout == identity_stdout})
        short = []
        for kind in EDIT_TYPES:
            candidate = by_original[sid][kind]
            details, unchanged, reason = None, None, None
            if candidate['edit_generation_status'] != 'CHANGED':
                reason = candidate['edit_generation_status']
            elif control_status != 'STABLE':
                reason = control_status
            else:
                details, edited_stdout = execution(runner, candidate['code'], sample)
                unchanged = edited_stdout == baseline_stdout
                if details['status'] not in PASS:
                    reason = details['status']
                elif not unchanged:
                    reason = 'OUTPUT_CHANGED'
            accept = reason is None
            checks.append({'sample_id': candidate['sample_id'], 'original_sample_id': sid,
                           'problem_id': original['problem_id'], 'label': original['label'],
                           'generator': original.get('generator'), 'edit_type': kind,
                           'kept': accept, 'drop_reason': reason,
                           'edit_generation_status': candidate['edit_generation_status'],
                           'control_status': control_status, 'stdout_identical_to_original': unchanged,
                           'execution': details})
            if accept:
                validated = dict(candidate, validation_status=details['status'],
                                 behavior_unchanged=True, identity_control='STABLE',
                                 sample_input_sha256=original['sample_input_sha256'],
                                 sample_output_sha256=original['sample_output_sha256'],
                                 baseline_stdout_sha256=baseline['stdout_sha256'],
                                 validated_stdout_sha256=details['stdout_sha256'])
                kept.append(validated)
            short.append(kind + '=' + ('KEEP' if accept else str(reason)))
        print(f'{number}/{len(originals)} {sid}: control={control_status}; ' + '; '.join(short), flush=True)
    return kept, checks, controls


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--set', dest='dataset', type=Path, default=Path('pilot_set.jsonl'))
    parser.add_argument('--edited', type=Path, default=Path('edited.jsonl'))
    parser.add_argument('--tests', type=Path, default=Path('tests'))
    parser.add_argument('--task3-summary', type=Path, default=Path('validation_summary.json'))
    parser.add_argument('--task3-results', type=Path, default=Path('validation_results.jsonl'))
    parser.add_argument('--image', type=Path, default=Path('../containers/python312.sif'))
    parser.add_argument('--expected-pairs', type=int, default=11)
    parser.add_argument('--out-dir', type=Path, default=Path('.'))
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        if sys.version_info[:2] != (3, 12):
            raise Task4Error('Use the Python 3.12 Task 4 environment.')
        originals, samples, candidates, previous = prepare(args)
        print(f'Inputs verified: {len(originals)} originals; {len(candidates)} candidates; {len(originals)} identity reruns planned.')
        if args.dry_run:
            print('Dry run complete. No solution execution and no result files written.')
            return 0
        names = ('edited_checked.jsonl', 'edit_validation_results.jsonl',
                 'identity_controls.jsonl', 'edit_validation_summary.json')
        paths = [args.out_dir / n for n in names]
        check_new_outputs(paths)
        # Keep exactly the Task 3 resource limits; do not silently loosen them.
        for key in ('cpu_seconds', 'wall_seconds', 'memory_mb', 'output_bytes'):
            value = previous['limits'][key]
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise Task4Error('Invalid Task 3 resource limit: ' + key)
            if key != 'wall_seconds' and (not isinstance(value, int) or isinstance(value, bool)):
                raise Task4Error('Expected an integer Task 3 resource limit: ' + key)
            setattr(args, key, value)
        runner = task3.Runner(args)
        if runner.metadata['image_sha256'] != previous['runner']['image_sha256']:
            raise Task4Error('Container differs from Task 3. Reuse the original image; do not pull it again.')
        runner.preflight()
        if runner.metadata['python_version'] != previous['runner']['python_version']:
            raise Task4Error('Container Python version differs from Task 3.')
        kept, checks, controls = validate(originals, samples, candidates, runner)
        report = {'completed_at_utc': datetime.now(timezone.utc).isoformat(),
                  'original_solutions': len(originals), 'candidate_edits': len(candidates),
                  'edits_kept': len(kept), 'edits_dropped': len(checks) - len(kept),
                  'identity_control_counts': dict(Counter(r['control_status'] for r in controls)),
                  'by_edit_type': {kind: {
                      'attempted': sum(r['edit_type'] == kind for r in checks),
                      'kept': sum(r['edit_type'] == kind and r['kept'] for r in checks),
                      'dropped': sum(r['edit_type'] == kind and not r['kept'] for r in checks),
                      'drop_reasons': dict(Counter(r['drop_reason'] for r in checks if r['edit_type'] == kind and not r['kept']))}
                      for kind in EDIT_TYPES},
                  'kept_by_label': dict(Counter(r['label'] for r in kept)),
                  'kept_by_generator': dict(Counter(r.get('generator') or 'human' for r in kept)),
                  'runner': runner.metadata, 'limits': previous['limits'],
                  'host_python_version': sys.version.split()[0], 'black_version': BLACK_VERSION,
                  'inputs': [{'path': str(p), 'sha256': sha(p.read_bytes())} for p in
                             (args.dataset, args.edited, args.task3_summary, args.task3_results)],
                  'comparison': 'Both originals and edit must pass Task 3 sample comparison; identity and edit stdout must match baseline byte for byte.',
                  'scope': 'Supplied sample files only; not proof of equivalence for every possible input.'}
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for path, rows in zip(paths[:3], (kept, checks, controls)):
            write_jsonl(path, rows)
        with paths[3].open('x', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False); f.write('\n')
        print(json.dumps(report['by_edit_type'], indent=2))
        print(f'Kept {len(kept)}/{len(candidates)} edits. Saved results in {args.out_dir.resolve()}.')
        return 0
    except (Task4Error, task3.CheckError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print('EDIT CHECKER ERROR: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
