#!/usr/bin/env python3
"""Task 33 sample-test validation of 200 unique normalized original programs.

Each accepted Task29 edit is byte-identical after normalization to its parent;
therefore one normalized run per original suffices for the edited views.
Never claim universal semantic equivalence from a single sample test.
"""
from __future__ import annotations
import argparse, csv, json, hashlib, os, re, signal, sys, tempfile
from pathlib import Path
from collections import Counter

ROOT=Path.cwd()
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from pilot import check_function as checker
from task33_prepare import load, check, T29, HERE
LIMITS=dict(cpu_seconds=3,wall_seconds=8.0,memory_mb=256,output_bytes=1024*1024)

def sha(b):return hashlib.sha256(b).hexdigest()
def safe_save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=(json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode('utf-8')
    if path.exists():
        check(path.read_bytes()==data,'Existing result differs, refusing overwrite: '+str(path));return
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.task33_')
    try:
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def evaluate(runner,code,sample_input):
    res=runner.run(code,sample_input)
    stderr=res['stderr'].decode('utf-8','replace')
    check(not re.search(r'(?m)^(FATAL|ERROR):',stderr),'Runner infrastructure failure '+stderr[:300])
    success=(res['returncode']==0 and not res['timed_out'] and not res['output_limit_reached'])
    status='SUCCESS' if success else ('TIMEOUT' if res['timed_out'] else 'OUTPUT_LIMIT' if res['output_limit_reached'] else 'RUN_ERROR')
    return {'status':status,'stdout_sha256':sha(res['stdout']),'returncode':res['returncode'],
            'timed_out':res['timed_out'],'output_limit_reached':res['output_limit_reached'],
            'stderr_sha256':sha(res['stderr']),'seconds':res['seconds']}

def main():
    p=argparse.ArgumentParser();p.add_argument('--image',default='containers/python312.sif');a=p.parse_args()
    check(sys.version_info[:2]==(3,12),'Run with original Task29 Python 3.12 environment')
    originals,edits,types=load()
    runner=checker.Runner(argparse.Namespace(image=Path(a.image),**LIMITS));runner.preflight()
    check(runner.metadata['python_version'].startswith('3.12.'),'Unexpected runner Python version')
    fixture_manifest=json.loads((T29/'task29_sample_manifest.json').read_text())
    records=[]
    checkdir=HERE/'behavior_checkpoints';checkdir.mkdir(parents=True,exist_ok=True)
    for k,r in enumerate(originals,1):
        sid=r['sample_id'];pid=r['problem_id'];p=checkdir/(sid+'.json')
        fixture_path=T29/'sample_tests'/pid/'input.txt'
        sample_bytes=fixture_path.read_bytes();manifest=fixture_manifest['files'][pid]['input.txt']
        check(sha(sample_bytes)==manifest['sha256'] and len(sample_bytes)==manifest['bytes'],'Sample fixture changed '+pid)
        baseline=json.loads((T29/'results/checkpoints'/(sid+'.json')).read_text())
        check(baseline['original_code_sha256']==r['original_code_sha256'] and baseline['sample_input_sha256']==sha(sample_bytes),'Baseline checkpoint changed '+sid)
        if p.exists():
            item=json.loads(p.read_text())
            check(item['sample_id']==sid and item['normalized_code_sha256']==r['normalized_code_sha256'] and item['sample_input_sha256']==sha(sample_bytes),'Existing checkpoint incompatible '+sid)
        else:
            got=evaluate(runner,r['normalized_code'],sample_bytes)
            ctl=baseline['identity_status'];old=baseline['baseline']
            valid=(ctl=='STABLE_SUCCESS' and old['returncode']==0 and not old['timed_out'] and not old['output_limit_reached'])
            good=(got['status']=='SUCCESS' and got['stdout_sha256']==old['stdout_sha256'])
            status=('VALIDATED_SAME_SAMPLE_OUTPUT' if valid and good else
                    'BASELINE_FAILURE_UNVERIFIED' if not valid else
                    'NORMALIZATION_BEHAVIOR_CHANGED_OR_FAILED')
            item={'sample_id':sid,'problem_id':pid,'label':int(r['label']),'normalized_code_sha256':r['normalized_code_sha256'],
                  'original_code_sha256':r['original_code_sha256'],'sample_input_sha256':sha(sample_bytes),
                  'baseline_stdout_sha256':old['stdout_sha256'],'baseline_status':old['status'],
                  'baseline_identity_status':ctl,'normalized_execution':got,'decision':status}
            safe_save(p,item)
        records.append(item)
        if k%20==0 or k==200:
            print(f'[{k}/200] behavior checks saved; decisions={dict(Counter(v["decision"] for v in records))}',flush=True)
    check(len(records)==200,'Incorrect number of normalized execution results')
    checks=Counter(r['decision'] for r in records)
    # Task29 validated edits must all come from successful originals; if a
    # normalized parent fails, descendants must be excluded from primary analysis.
    stable={r['sample_id'] for r in records if r['decision']=='VALIDATED_SAME_SAMPLE_OUTPUT'}
    invalid_edits=[e['sample_id'] for e in edits if e['original_sample_id'] not in stable]
    out=HERE/'task33_behavior_200.csv'
    fields=['sample_id','problem_id','label','normalized_code_sha256','original_code_sha256','sample_input_sha256',
            'baseline_stdout_sha256','baseline_status','baseline_identity_status','normalized_status','normalized_stdout_sha256','decision']
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in records:w.writerow({
            **{k:r[k] for k in fields if k in r},
            'normalized_status':r['normalized_execution']['status'],
            'normalized_stdout_sha256':r['normalized_execution']['stdout_sha256']})
    summary={'originals':200,'normalized_edits':len(edits),'decisions':dict(checks),
             'normalized_edited_programs_with_validated_parent':len(edits)-len(invalid_edits),
             'normalized_edits_excluded_due_to_parent_failure':invalid_edits,
             'scope':'one sample input per CodeNet problem; cannot prove semantic equivalence universally',
             'runner_metadata':runner.metadata}
    safe_save(HERE/'task33_behavior_summary.json',summary)
    # SCORE ALL 200 normalized programs, even if behavior could not be verified;
    # failed cases are flagged and excluded from the primary robustness claim.
    base=[]
    for r in originals:
        base.append(dict(sample_id=r['sample_id'],original_sample_id=r['sample_id'],problem_id=r['problem_id'],
                         source=r['source'],label=int(r['label']),split='evaluation',
                         code=r['normalized_code'],code_sha256=r['normalized_code_sha256'],
                         original_code_sha256=r['original_code_sha256'],
                         validation_status='TASK33_BEHAVIOR_CHECKED',
                         behavior_decision=next(v['decision'] for v in records if v['sample_id']==r['sample_id'])))
    base.sort(key=lambda x:x['sample_id'])
    shards=[base[i:i+50] for i in range(0,200,50)]
    for i,rr in enumerate(shards,1):
        dest=HERE/f'task33_shard_{i:02d}_inputs.jsonl'
        content=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rr).encode('utf-8')
        if dest.exists():check(dest.read_bytes()==content,'Existing shard changed: '+str(dest))
        else:dest.write_bytes(content)
    print('PASS: 200 normalized original behavior checks completed; counts',dict(checks))
    print('PASS: 4 verified GPU scoring shards of 50 normalized programs each')
    print('Primary robustness eligible normalized edits:',len(edits)-len(invalid_edits),'of',len(edits))
    print('WROTE:',out)
    print('NEXT: sbatch results/task33_normalization/task33_score_all.sbatch',flush=True)

if __name__=='__main__':main()
