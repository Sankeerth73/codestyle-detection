#!/usr/bin/env python3
"""Task 24: verify frozen 300-program dataset + Task10 baseline, prepare 2 x 126 originals.
Run at repo root. Python standard library only. Never changes original code or existing pilot scores.
"""
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path('results/task24_main')
CANON = ROOT / 'canonical_300_scoring_inputs.jsonl'
PILOT = Path('results/task9_gpt_pilot/task10_pilot_48_FINAL.csv')
REPORT = Path('results/task9_gpt_pilot/task10_final_verification_report.json')

def require(ok, why):
    if not ok:
        raise ValueError('STOP: ' + why)

def load_jsonl(path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]

def load_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def sha(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def main():
    for p in (CANON, PILOT, REPORT):
        require(p.exists(), f'missing {p}; do not regenerate/replace existing source data')
    rows = load_jsonl(CANON)
    require(len(rows)==300, f'frozen input needs 300 records, found {len(rows)}')
    require(len(set(r['sample_id'] for r in rows))==300, 'duplicate sample identifiers')
    require(len(set(r['code_sha256'] for r in rows))==300, 'duplicate code hashes')
    require(Counter(r['source'] for r in rows)=={'Project CodeNet':150, 'GPT-4o-mini':75,'Qwen2.5-Coder-7B-Instruct':75}, 'original author source counts differ')
    require(Counter(r['split'] for r in rows)=={'calibration':100,'evaluation':200}, 'calibration/evaluation counts differ')
    require(Counter(bool(r['pilot']) for r in rows)=={True:48,False:252}, 'pilot/nonpilot counts differ')
    groups = defaultdict(list)
    for r in rows:
        require(sha(r['code']) == r['code_sha256'], 'frozen original code changed: '+r['sample_id'])
        require(int(r['label']) in (0,1),'invalid label')
        require(r['sample_id'] == r['problem_id']+'_'+('human' if int(r['label'])==0 else ('gpt' if r['source']=='GPT-4o-mini' else 'qwen')), 'sample source/id mismatch: '+r['sample_id'])
        require((int(r['label']) == 0) == (r['source']=='Project CodeNet'), 'label/source mismatch: '+r['sample_id'])
        require(r['pilot'] is False or r['split']=='calibration', 'pilot outside calibration')
        groups[r['problem_id']].append(r)
    require(len(groups)==150,'not 150 unique problem IDs')
    for pid, g in groups.items():
        require(len(g)==2 and {int(r['label']) for r in g}=={0,1},'missing/duplicate human-AI pair: '+pid)
        require(len({r['split'] for r in g})==1 and len({r['pilot'] for r in g})==1,'pair split/pilot mismatch: '+pid)
    require(sum(g[0]['split']=='calibration' for g in groups.values())==50,'not 50 calibration problems')
    require(sum(g[0]['split']=='evaluation' for g in groups.values())==100,'not 100 evaluation problems')
    require(sum(g[0]['pilot'] for g in groups.values())==24,'not 24 pilot problems')
    pilot=load_csv(PILOT)
    require(len(pilot)==48 and len(set(r['sample_id'] for r in pilot))==48,'Task10 baseline not 48 unique records')
    source_by_id={r['sample_id']:r for r in rows}
    for r in pilot:
        sid=r['sample_id']
        require(sid in source_by_id and source_by_id[sid]['pilot'] is True, 'Task10 ID not in frozen pilot: '+sid)
        z=source_by_id[sid]
        require(z['code_sha256']==r['code_sha256'] and z['problem_id']==r['problem_id'], 'Task10 code hash/ID mismatch: '+sid)
        require(int(z['label'])==int(r['label']) and z['split']=='calibration', 'Task10 label/split mismatch: '+sid)
        model='GPT' if any(x['source']=='GPT-4o-mini' for x in groups[z['problem_id']]) else 'Qwen'
        require(r['assigned_model']==model, 'Task10 assigned model mismatch: '+sid)
        for k in ('binoculars_score','fast_detect_gpt_score','semeval_score'):
            import math
            require(math.isfinite(float(r[k])),'nonfinite Task10 score: '+sid+'/'+k)
    require({r['sample_id'] for r in pilot} == {r['sample_id'] for r in rows if r['pilot']},'frozen pilot IDs do not match Task10')
    report=json.loads(REPORT.read_text(encoding='utf-8'))
    require(report['records']==48 and report['problems']==24, 'Task10 baseline report invalid')
    require('configs' in report and all(k in report['configs'] for k in ('binoculars','fast_detect_gpt','semeval')), 'Task10 metadata missing')
    main_pids=sorted(pid for pid,g in groups.items() if not g[0]['pilot'])
    require(len(main_pids)==126,'nonpilot problem count mismatch')
    shards={}
    for shard, selected in enumerate((main_pids[:63],main_pids[63:]),1):
        chosen=[row for pid in selected for row in sorted(groups[pid],key=lambda r:int(r['label']))]
        require(len(chosen)==126 and Counter(int(r['label']) for r in chosen)=={0:63,1:63},'invalid paired shard balance')
        out=ROOT/f'task24_shard_{shard:02d}_inputs.jsonl'
        out.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in chosen),encoding='utf-8')
        shards[f'{shard:02d}']={'file':str(out),'problem_count':63,'program_count':126,'input_sha256':hashlib.sha256(out.read_bytes()).hexdigest(), 'split_counts':dict(Counter(r['split'] for r in chosen))}
    result={'status':'PREPARED_AND_VERIFIED','frozen_source':str(CANON),'frozen_sha256':hashlib.sha256(CANON.read_bytes()).hexdigest(), 'pilot_baseline':str(PILOT),'pilot_existing':48,'programs_to_score':252,'main_problem_pairs':126,'main_human':126,'main_gpt':63,'main_qwen':63,'shards':shards,'note':'Original frozen code and Task10 pilot scores are unchanged. The evaluation split must not be used for threshold calibration.'}
    (ROOT/'task24_preparation_report.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print('PASS: frozen original 300 programs / 150 pairs / 300 unique hashes')
    print('PASS: 50 calibration problems and 100 held-out evaluation problems; 24 pilot pairs match Task10 hashes/scores')
    print('PREPARED: 252 nonpilot original programs = 126 human + 63 GPT + 63 Qwen')
    print('PREPARED: 2 verified shards of 126 original programs (63 complete pairs each)')
    print('NEXT: sbatch results/task24_main/task24_score_all.sbatch')

if __name__=='__main__': main()
