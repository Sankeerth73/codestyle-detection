#!/usr/bin/env python3
"""Main CodeNet functional-status audit; retain incorrect AI code for detection.

Shares the isolated RC/Slurm/Apptainer runner and one-sample comparison logic
with pilot/check_function.py, but intentionally does NOT apply its DROP filter.

Example (inside an Explorer Slurm compute session):
 python3 scripts/validate_main.py tests \
   --human data/validation_inputs/p00036/human.jsonl \
   --ai data/validation_inputs/p00036/ai.jsonl \
   --tests data/validation_inputs/p00036/tests \
   --expected-pairs 1 --image containers/python312.sif \
   --out-dir results/main_p00036_inclusive
"""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from pilot import check_function as pilot_checker  # noqa: E402


def make_record(pair, role, check):
    """Preserve BOTH human and AI code, irrespective of functional status."""
    original = pair[role]
    code = original['code']
    return {
        'schema_version': 2,
        'sample_id': f"{pair['problem_id']}_{role}",
        'pair_id': pair['problem_id'],
        'problem_id': pair['problem_id'],
        'partition': original.get('partition', pair['ai'].get('partition')),
        'language': original.get('language', 'Python'),
        'label': 'human' if role == 'human' else 'machine',
        'generator': None if role == 'human' else original.get('generator', original.get('model_returned', original.get('model', 'unknown'))),
        'code': code,
        'code_sha256': pilot_checker.sha(code.encode('utf-8')),
        'functional_status': check['status'],
        'validation_status': check['status'],
        'sample_test_passed': check['status'] in pilot_checker.PASS,
        'validation_scope': 'one supplied sample input/output file pair',
        'selected_for_detector_evaluation': True,
        'detector_processing_status': 'NOT_RUN',
        'sample_input_sha256': pilot_checker.sha(pair['input']),
        'sample_output_sha256': pilot_checker.sha(pair['expected']),
        'original_record': original,
    }


def evaluate_and_preserve(pairs, runner):
    log, dataset, statuses = [], [], []
    for index, pair in enumerate(pairs, 1):
        results = {who: pilot_checker.evaluate(runner, pair[who], pair) for who in ('human', 'ai')}
        h_status, ai_status = results['human']['status'], results['ai']['status']
        human_pass = h_status in pilot_checker.PASS
        pair_both_pass = human_pass and ai_status in pilot_checker.PASS
        problem_id = pair['problem_id']
        dataset.extend(make_record(pair, who, results[who]) for who in ('human', 'ai'))
        log.append({
            'problem_id': problem_id,
            'generator': pair['ai'].get('generator'),
            'partition': pair['ai'].get('partition'),
            'ai_file': pair['ai_file'],
            'selected_for_detector_evaluation': True,
            'both_pass_sample': pair_both_pass,
            'human_reference_review_required': not human_pass,
            'human': results['human'],
            'ai': results['ai'],
            'sample_input_sha256': pilot_checker.sha(pair['input']),
            'expected_output_sha256': pilot_checker.sha(pair['expected']),
            'human_code_sha256': pilot_checker.sha(pair['human']['code'].encode('utf-8')),
            'ai_code_sha256': pilot_checker.sha(pair['ai']['code'].encode('utf-8')),
        })
        statuses.append({
            'problem_id': problem_id,
            'partition': pair['ai'].get('partition', ''),
            'generator': pair['ai'].get('generator', ''),
            'human_functional_status': h_status,
            'ai_functional_status': ai_status,
            'both_pass_sample': str(pair_both_pass).lower(),
            'selected_for_detector_evaluation': 'true',
            'human_reference_review_required': str(not human_pass).lower(),
            'human_code_sha256': log[-1]['human_code_sha256'],
            'ai_code_sha256': log[-1]['ai_code_sha256'],
            'detector_processing_status': 'NOT_RUN',
        })
        print(f"{index}/{len(pairs)} {problem_id}: human {h_status}; AI {ai_status}; "
              f"PRESERVED for detection", flush=True)
    return log, dataset, statuses


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['tests'])
    p.add_argument('--human', type=Path, required=True)
    p.add_argument('--ai', type=Path, nargs='+', required=True)
    p.add_argument('--tests', type=Path, required=True)
    p.add_argument('--image', type=Path, default=Path('containers/python312.sif'))
    p.add_argument('--out-dir', type=Path, required=True)
    p.add_argument('--expected-pairs', type=int, required=True)
    p.add_argument('--cpu-seconds', type=int, default=3)
    p.add_argument('--wall-seconds', type=float, default=8)
    p.add_argument('--memory-mb', type=int, default=256)
    p.add_argument('--output-bytes', type=int, default=1024 * 1024)
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args(argv)

    try:
        if (min(args.cpu_seconds, args.memory_mb, args.output_bytes, args.expected_pairs) <= 0
                or not math.isfinite(args.wall_seconds) or args.wall_seconds <= 0):
            raise pilot_checker.CheckError('Limits and expected-pairs must be positive.')
        pairs = pilot_checker.load_pairs(args)
        print(f'Inputs verified: {len(pairs)} human/AI pairs; {2 * len(pairs)} programs; '
              f'{len(pairs)} sample input/output pairs.')
        print('Main-study policy: preserve AI even if output is wrong, code crashes, or times out.')
        print('One supplied sample test per problem; sample PASS is NOT proof of full correctness.')
        if args.dry_run:
            print('Dry run complete. No candidate was executed; no outputs written.')
            return 0
        names = ('detection_set.jsonl', 'validation_results.jsonl',
                 'validation_summary.json', 'functional_status.csv')
        for name in names:
            if (args.out_dir / name).exists():
                raise pilot_checker.CheckError('Not overwriting existing results: ' +
                                               str(args.out_dir / name) + '. Choose a new --out-dir.')
        runner = pilot_checker.Runner(args)
        runner.preflight()
        log, dataset, statuses = evaluate_and_preserve(pairs, runner)
        summary = {
            'schema_version': 2,
            'completed_at_utc': datetime.now(timezone.utc).isoformat(),
            'pairs_checked': len(pairs),
            'pairs_selected_for_detector_evaluation': len(pairs),
            'programs_in_detection_set': len(dataset),
            'pairs_both_pass_sample': sum(row['both_pass_sample'] for row in log),
            'pairs_with_ai_nonpassing_sample': sum(row['ai']['status'] not in pilot_checker.PASS for row in log),
            'human_reference_review_required': sum(row['human_reference_review_required'] for row in log),
            'human_status_counts': dict(Counter(row['human']['status'] for row in log)),
            'ai_status_counts': dict(Counter(row['ai']['status'] for row in log)),
            'retention_policy': 'Do not exclude AI code because of functional failure. Record functional status separately. Check detector compatibility independently.',
            'sample_scope': 'One supplied CodeNet sample input/output pair per problem (not exhaustive correctness).',
            'limitations': 'Some detectors may be unable to process syntactically invalid inputs; record those failures without silently dropping code.',
            'runner': runner.metadata,
            'limits': {key: getattr(args, key) for key in ('cpu_seconds', 'wall_seconds', 'memory_mb', 'output_bytes')},
            'input_files': [{'path': str(path), 'sha256': pilot_checker.sha(path.read_bytes())}
                            for path in [args.human] + args.ai],
        }
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for filename, rows in ((names[0], dataset), (names[1], log)):
            with (args.out_dir / filename).open('x', encoding='utf-8') as f:
                for row in rows:
                    f.write(json.dumps(row, ensure_ascii=False) + '\n')
        with (args.out_dir / names[2]).open('x', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
            f.write('\n')
        with (args.out_dir / names[3]).open('x', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=list(statuses[0]))
            writer.writeheader()
            writer.writerows(statuses)
        print(f"Saved {len(dataset)} human/AI programs across {len(pairs)} pairs. "
              f"No AI solutions dropped. Results: {args.out_dir.resolve()}")
        return 0
    except (pilot_checker.CheckError, OSError, ValueError, KeyError,
            subprocess.SubprocessError) as exc:
        print('MAIN VALIDATION ERROR: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
