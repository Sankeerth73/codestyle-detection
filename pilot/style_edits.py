#!/usr/bin/env python3
"""Task 4: create three independent style candidates for each retained original."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from task4_common import (BLACK_VERSION, Task4Error, black_module, check_new_outputs,
                          generate, load_originals, sha, write_jsonl)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--set', dest='dataset', type=Path, default=Path('pilot_set.jsonl'))
    parser.add_argument('--out', type=Path, default=Path('edited.jsonl'))
    parser.add_argument('--summary', type=Path, default=Path('edit_generation_summary.json'))
    parser.add_argument('--expected-pairs', type=int, default=11)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        if sys.version_info[:2] != (3, 12):
            raise Task4Error('Use Python 3.12 for Task 4 generation, matching the validation container.')
        originals = load_originals(args.dataset, args.expected_pairs)
        black_module()
        print(f'Inputs verified: {len(originals)} original solutions; {3 * len(originals)} style candidates planned.')
        if args.dry_run:
            print('Dry run complete. No candidates written and no solutions executed.')
            return 0
        check_new_outputs([args.out, args.summary])
        digest = sha(args.dataset.read_bytes())
        candidates = generate(originals, digest)
        summary = {'created_at_utc': datetime.now(timezone.utc).isoformat(),
                   'pilot_set_sha256': digest, 'original_solutions': len(originals),
                   'candidate_rows': len(candidates), 'python_version': sys.version.split()[0],
                   'black_version': BLACK_VERSION,
                   'counts': {kind: dict(Counter(r['edit_generation_status'] for r in candidates if r['edit_type'] == kind))
                              for kind in ('format', 'naming', 'comments')},
                   'notes': 'Each candidate starts from unchanged original code. NO_CHANGE and GENERATION_ERROR are not valid changed edits.'}
        write_jsonl(args.out, candidates)
        with args.summary.open('x', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False); f.write('\n')
        print(json.dumps(summary['counts'], indent=2))
        print('Saved ' + str(args.out) + '. No solution code was executed. Run check_edits.py on RC next.')
        return 0
    except (Task4Error, OSError, ValueError, KeyError) as exc:
        print('EDIT GENERATION ERROR: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
