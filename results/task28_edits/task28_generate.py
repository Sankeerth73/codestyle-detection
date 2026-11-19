#!/usr/bin/env python3
"""Task 28: deterministic, independent pilot-policy style edits on 200 held-out originals.

No solution code is executed. This script is *only* candidate generation; behavior
validation and unchanged-code controls are postponed to Task 29.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

from task4_common import (
    BLACK_VERSION, EDIT_TYPES, Task4Error, TRANSFORMS, black_module, sha,
)

DEFAULT_INPUT = Path('results/task24_main/canonical_300_scoring_inputs.jsonl')
DEFAULT_VERIFIED = Path('results/task24_main/task24_verified_300_scores.csv')
DEFAULT_OUT = Path('results/task28_edits')
# SHA256 of the exact frozen input shipped in Task 24. Protects source provenance.
FROZEN_SHA256 = '094ed3f53a97bf386278a6efdc18081d384386c6dbb8216d43e290dc3869284a'
OUTPUT_NAMES = (
    'task28_evaluation_originals_200.jsonl',
    'task28_600_candidates.jsonl',
    'task28_candidate_inventory.csv',
    'task28_generation_summary.json',
)


def ensure(ok: bool, message: str) -> None:
    if not ok:
        raise Task4Error(message)


def read_jsonl(path: Path):
    ensure(path.is_file(), f'Missing input: {path}')
    rows = []
    for line_no, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if line.strip():
            item = json.loads(line)
            ensure(isinstance(item, dict), f'Non-object JSONL record: {path}:{line_no}')
            rows.append(item)
    return rows


def load_inputs(input_path: Path, score_path: Path):
    ensure(input_path.is_file() and score_path.is_file(),
           f'Task 24 source files missing: {input_path}, {score_path}')
    raw_sha = sha(input_path.read_bytes())
    ensure(raw_sha == FROZEN_SHA256,
           f'Task 24 input differs from frozen verified input ({raw_sha}). STOP; do not alter original codes.')
    full = read_jsonl(input_path)
    ensure(len(full) == 300, 'Expected 300 frozen Task 24 original program records')
    by_id = {}
    full_pairs = defaultdict(list)
    for row in full:
        sid, pid = row.get('sample_id'), row.get('problem_id')
        ensure(isinstance(sid, str) and sid not in by_id, f'Duplicate sample ID: {sid}')
        ensure(row.get('pair_id') == pid and row.get('label') in (0, 1), f'Invalid pair/label: {sid}')
        ensure(isinstance(row.get('code'), str) and row['code'].strip(), f'Missing code: {sid}')
        ensure(sha(row['code'].encode('utf-8')) == row.get('code_sha256'), f'Code SHA256 mismatch: {sid}')
        ensure(row.get('split') in ('calibration', 'evaluation'), f'Invalid split: {sid}')
        by_id[sid] = row
        full_pairs[pid].append(row)
    ensure(len(full_pairs) == 150, 'Expected 150 distinct original problems')
    ensure(all(len(rr)==2 and sorted(r['label'] for r in rr)==[0,1] for rr in full_pairs.values()),
           'Each problem must have exactly one human and one AI program')
    with score_path.open(newline='', encoding='utf-8-sig') as fp:
        verified = list(csv.DictReader(fp))
    ensure(len(verified)==300, 'Task24 final verification CSV must contain exactly 300 scored programs')
    vid = {}
    for row in verified:
        sid = row.get('sample_id')
        ensure(sid not in vid and sid in by_id, f'Missing or duplicate scored record: {sid}')
        orig = by_id[sid]
        ensure(row.get('code_sha256')==orig['code_sha256'], f'Task24 score code differs: {sid}')
        ensure(row.get('split')==orig['split'], f'Task24 score split differs: {sid}')
        ensure(row.get('problem_id')==orig['problem_id'], f'Task24 score problem differs: {sid}')
        ensure(row.get('label')==str(orig['label']), f'Task24 score label differs: {sid}')
        vid[sid]=row
    ensure(set(vid)==set(by_id), 'Task24 verified scores do not match all frozen original IDs')
    originals = [r for r in full if r['split']=='evaluation']
    ensure(len(originals)==200 and len({r['problem_id'] for r in originals})==100,
           'Expected precisely 200 held-out evaluation originals / 100 pairs')
    ensure(not any(r.get('pilot') for r in originals), 'Pilot record leaked into evaluation originals')
    ensure(Counter((r['label'], r['source']) for r in originals)=={
        (0,'Project CodeNet'):100,(1,'GPT-4o-mini'):50,(1,'Qwen2.5-Coder-7B-Instruct'):50
    },'Expected 100 human, 50 GPT, and 50 Qwen in evaluation')
    for r in originals:
        try:
            ast.parse(r['code'])
        except SyntaxError as exc:
            raise Task4Error(f'Original Python AST parse failed: {r["sample_id"]}: {exc}') from exc
    ensure({r['problem_id'] for r in originals}.isdisjoint(
        {r['problem_id'] for r in full if r['split']=='calibration'}),
        'Calibration/evaluation problem overlap')
    return originals, raw_sha


def make_rows(originals, source_sha):
    rows = []
    for orig in originals:
        for kind in EDIT_TYPES:
            status, details, edited = 'CHANGED', {}, orig['code']
            try:
                edited, details = TRANSFORMS[kind](orig['code'])
                if edited == orig['code']:
                    status = 'NO_CHANGE'
            except Exception as exc:
                status = 'GENERATION_ERROR'
                details = {'reason': f'{type(exc).__name__}: {str(exc)[:500]}'}
                edited = orig['code']
            assert status in ('CHANGED','NO_CHANGE','GENERATION_ERROR')
            rows.append({
                'schema_version': 2,
                'sample_id': orig['sample_id'] + '_' + kind,
                'original_sample_id': orig['sample_id'],
                'pair_id': orig['problem_id'], 'problem_id': orig['problem_id'],
                'split': 'evaluation', 'label': 'machine' if orig['label']==1 else 'human',
                'label_numeric': orig['label'], 'source': orig['source'],
                'language': 'Python', 'generator': orig['source'] if orig['label']==1 else None,
                'edit_type': kind, 'code': edited,
                'code_sha256': sha(edited.encode('utf-8')),
                'original_code_sha256': orig['code_sha256'],
                'task24_frozen_inputs_sha256': source_sha,
                'edit_generation_status': status,
                'transformation': details,
                'validation_status': 'NOT_RUN',
                'identity_control': 'NOT_RUN',
                'note': 'Candidate only. Task29 determines functional validity and stable controls.'
            })
    ensure(len(rows) == 600 and len({r['sample_id'] for r in rows})==600,
           'Candidate count/uniqueness error')
    ensure(Counter(r['edit_type'] for r in rows)=={'format':200,'naming':200,'comments':200},
           'Edit-type count mismatch')
    ensure(all(r['edit_generation_status']!='CHANGED' or r['code_sha256'] != r['original_code_sha256'] for r in rows),
           'Invalid CHANGED hash')
    return rows


def save_outputs(out: Path, originals, rows, frozen_sha, input_path, score_path):
    out.mkdir(parents=True,exist_ok=True)
    collision=[str(out/n) for n in OUTPUT_NAMES if (out/n).exists()]
    ensure(not collision,'Refusing to overwrite existing Task28 outputs: ' + ', '.join(collision))
    counts = {kind: dict(Counter(r['edit_generation_status'] for r in rows if r['edit_type']==kind))
              for kind in EDIT_TYPES}
    summary = {
        'task': 28, 'created_at_utc':datetime.now(timezone.utc).isoformat(),
        'scope': 'held-out evaluation only', 'selection_policy':'original 100 evaluation problems / 200 programs',
        'source_task24_input':str(input_path), 'source_task24_input_sha256':frozen_sha,
        'source_task24_verified_scores_csv':str(score_path),
        'python_version':sys.version.split()[0], 'black_version':BLACK_VERSION,
        'transformation_source':'Original pilot task4_common.py, copied without algorithm changes',
        'editing_policy':'Independent edits from each unchanged original; no stacking or score-dependent choices',
        'original_programs':200, 'original_pairs':100, 'original_human':100,
        'original_gpt':50,'original_qwen':50,
        'candidate_rows':len(rows), 'counts_by_type':counts,
        'total_changed_candidates':sum(r['edit_generation_status']=='CHANGED' for r in rows),
        'total_no_change':sum(r['edit_generation_status']=='NO_CHANGE' for r in rows),
        'total_generation_errors':sum(r['edit_generation_status']=='GENERATION_ERROR' for r in rows),
        'functional_validation':'NOT_RUN; defer to Task29',
        'identity_controls':'NOT_RUN; defer to Task29',
        'detector_scoring':'NOT_RUN; defer to Task30',
    }
    with tempfile.TemporaryDirectory(prefix='.task28_stage_',dir=out) as stage:
        st = Path(stage)
        def write_jsonl(name, records):
            with (st/name).open('w', encoding='utf-8') as fp:
                for record in records:
                    fp.write(json.dumps(record,ensure_ascii=False)+'\n')
        write_jsonl(OUTPUT_NAMES[0],originals)
        write_jsonl(OUTPUT_NAMES[1],rows)
        with (st/OUTPUT_NAMES[2]).open('w',newline='',encoding='utf-8') as fp:
            w=csv.DictWriter(fp,fieldnames=['sample_id','original_sample_id','problem_id','split',
                'label','source','edit_type','edit_generation_status','code_sha256','original_code_sha256',
                'validation_status','identity_control','failure_reason'])
            w.writeheader()
            for r in rows:
                w.writerow({
                    **{k:r.get(k,'') for k in w.fieldnames},
                    'failure_reason':r.get('transformation',{}).get('reason','')
                })
        (st/OUTPUT_NAMES[3]).write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        for name in OUTPUT_NAMES:
            os.replace(st/name,out/name)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=DEFAULT_INPUT)
    parser.add_argument('--verified',type=Path,default=DEFAULT_VERIFIED)
    parser.add_argument('--out',type=Path,default=DEFAULT_OUT)
    parser.add_argument('--preflight',action='store_true',help='Check inputs only; no Black dependency or outputs')
    args=parser.parse_args()
    try:
        originals,frozen_sha=load_inputs(args.input,args.verified)
        print('PASS: Frozen Task24 original 300 records and final verified scores match')
        print('PASS: Held-out subset = 200 originals / 100 pairs (100 human, 50 GPT, 50 Qwen)')
        print('PASS: Calibration excluded; all 200 original code hashes unchanged')
        if args.preflight:
            print('PREFLIGHT ONLY: No edits created; no original code executed.')
            return 0
        ensure(sys.version_info[:2] == (3,12),
               f'Generation requires Python 3.12 to match pilot; found {sys.version.split()[0]}')
        black_module()
        rows=make_rows(originals,frozen_sha)
        summary=save_outputs(args.out,originals,rows,frozen_sha,args.input,args.verified)
        print('DONE: 600/600 candidates attempted: 200 format + 200 naming + 200 comments')
        for k,vals in summary['counts_by_type'].items():
            print(f'  {k:9s} changed={vals.get("CHANGED",0):3d} no_change={vals.get("NO_CHANGE",0):3d} generation_error={vals.get("GENERATION_ERROR",0):3d}')
        print(f'CHANGED: {summary["total_changed_candidates"]}; NO_CHANGE: {summary["total_no_change"]}; GENERATION_ERROR: {summary["total_generation_errors"]}')
        print('No solutions executed; Task29 must validate edited behavior and identity controls.')
        print(f'WROTE: {args.out / OUTPUT_NAMES[1]}')
        print(f'WROTE: {args.out / OUTPUT_NAMES[3]}')
        return 0
    except (Task4Error, KeyError, ValueError, OSError, json.JSONDecodeError) as exc:
        print('STOP: '+str(exc),file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
