#!/usr/bin/env python3
"""Task 29: paired sample-run equivalence + unchanged-code identity controls.

Work is isolated using the *existing* pilot Apptainer runner and resource limits.
Original programs are never modified. Resumable per-original JSON checkpoints.
Primary 'validated' edits require successful baseline/identity/edited runs and
identical stdout for the provided CodeNet sample. WRONG_OUTPUT baseline programs
can be retained if the edit preserves the original observable output; correctness
is a separate variable. Both-failing pairs are flagged separately, not called
validated. One sample is never proof of full semantic equivalence.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import csv, hashlib, json, os, re, signal, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))
try:
    from pilot import check_function as pilot_checker
except ImportError:
    pilot_checker = None

HERE = Path('results/task29_validation')
TASK28 = Path('results/task28_edits')
TESTS = HERE/'sample_tests'
OUT = HERE/'results'
LIMITS = dict(cpu_seconds=3, wall_seconds=8.0, memory_mb=256, output_bytes=1024*1024)
EDIT_TYPES = ('format','naming','comments')


def fail(message):
    raise ValueError('STOP: '+str(message))


def req(ok,message):
    if not ok:fail(message)


def sha(data): return hashlib.sha256(data).hexdigest()


def readjsonl(path):
    req(path.is_file(),f'Missing {path}')
    rows=[]
    with path.open(encoding='utf-8-sig') as f:
        for i,l in enumerate(f,1):
            if l.strip():
                obj=json.loads(l);req(isinstance(obj,dict),f'{path}:{i} not an object');rows.append(obj)
    return rows


def load_inputs():
    # Task28 verification already checks all candidate hashes against the frozen originals.
    from importlib.util import spec_from_file_location, module_from_spec
    script=TASK28/'task28_verify.py'
    req(script.is_file(),f'Missing verified Task28 script: {script}')
    spec=spec_from_file_location('task28_check_for_task29',str(script))
    module=module_from_spec(spec);spec.loader.exec_module(module)
    prev_argv=sys.argv[:]
    try:
        sys.argv=[str(script),'--dir',str(TASK28)]
        rc=module.main();req(rc==0,'Task28 verify failed')
    finally:sys.argv=prev_argv
    original=readjsonl(TASK28/'task28_evaluation_originals_200.jsonl')
    edits=readjsonl(TASK28/'task28_600_candidates.jsonl')
    orig_by_id={r['sample_id']:r for r in original}
    by_original=defaultdict(dict)
    for c in edits:
        oid=c['original_sample_id'];typ=c['edit_type']
        req(typ not in by_original[oid],f'Duplicate {typ} edit for {oid}')
        by_original[oid][typ]=c
    req(all(set(by_original[r['sample_id']])==set(EDIT_TYPES) for r in original),'Missing edit types')
    summary=json.loads((TASK28/'task28_generation_summary.json').read_text())
    req(summary['total_changed_candidates']==586 and summary['total_no_change']==14 and summary['total_generation_errors']==0,
        'Task28 summary changed from verified 586/14/0; inspect before continuing')
    manifest=json.loads((HERE/'task29_sample_manifest.json').read_text())
    req(manifest['problem_count']==100 and len(manifest['files'])==100,'Sample manifest count mismatch')
    req(set(manifest['files'])=={r['problem_id'] for r in original},'Sample tests differ from evaluation problems')
    tests={}
    for p in manifest['files']:
        d={}
        for filename,logical in (('input.txt','input'),('output.txt','expected')):
            path=TESTS/p/filename
            req(path.is_file(),f'Missing fixture {path}')
            data=path.read_bytes(); meta=manifest['files'][p][filename]
            req(sha(data)==meta['sha256'] and len(data)==meta['bytes'],f'Fixture modified: {path}')
            d[logical]=data;d[filename+'_sha256']=meta['sha256']
        tests[p]=d
    return original,by_original,tests,manifest


def check_runner(run,source,expected):
    r=run.run(source,expected['input'])
    err=r['stderr'].decode('utf-8',errors='replace')
    if re.search(r'(?m)^(FATAL|ERROR):',err):
        fail('Container infrastructure failure: '+err[:400])
    if r['timed_out'] or r['returncode'] in (-signal.SIGXCPU,128+signal.SIGXCPU):
        status='TIMEOUT'
    elif r['output_limit_reached']:
        status='OUTPUT_LIMIT'
    elif r['returncode']:
        status='SYNTAX_ERROR' if any(x in err for x in ('SyntaxError:','IndentationError:','TabError:')) else 'RUNTIME_ERROR'
    elif r['stdout']==expected['expected']:
        status='PASS'
    elif r['stdout'].split()==expected['expected'].split():
        status='PASS_WHITESPACE_NORMALIZED'
    else:
        status='WRONG_OUTPUT'
    result={'status':status,'returncode':r['returncode'],'timed_out':r['timed_out'],
            'output_limit_reached':r['output_limit_reached'],'seconds':r['seconds'],
            'stdout_sha256':sha(r['stdout']),'stdout_len':len(r['stdout']),
            'stderr_sha256':sha(r['stderr']),'stderr_preview':err[:500]}
    return result,r['stdout']


def identity_status(a,aout,b,bout):
    if (a['status'],a['returncode'],a['timed_out'],a['output_limit_reached']) != (
            b['status'],b['returncode'],b['timed_out'],b['output_limit_reached']) or aout!=bout:
        return 'UNSTABLE'
    if a['returncode']==0 and not a['timed_out'] and not a['output_limit_reached']:
        return 'STABLE_SUCCESS'
    return 'MATCHED_FAILURE_UNVERIFIED'


def classify_edit(status, control, baseline,baseline_out,edited,edit_out):
    if status=='NO_CHANGE':return 'UNCHANGED'
    if status=='GENERATION_ERROR':return 'GENERATION_ERROR'
    if control=='UNSTABLE':return 'IDENTITY_UNSTABLE'
    if control=='STABLE_SUCCESS':
        if edited['returncode']==0 and not edited['timed_out'] and not edited['output_limit_reached'] and edit_out==baseline_out:
            return 'VALIDATED_SAME_SAMPLE_OUTPUT'
        return 'BEHAVIOR_CHANGED_OR_FAILED'
    # Avoid presenting a matching crash or timeout as evidence of semantic equivalence.
    if ((edited['status'],edited['returncode'],edited['timed_out'],edited['output_limit_reached']) ==
            (baseline['status'],baseline['returncode'],baseline['timed_out'],baseline['output_limit_reached'])
            and edit_out==baseline_out):
        return 'MATCHED_FAILURE_UNVERIFIED'
    return 'FAILURE_CASE_DIVERGED'


def checkpoint_valid(checkpoint, row, edits, fixture):
    try:
        if checkpoint['original_sample_id']!=row['sample_id'] or checkpoint['original_code_sha256']!=row['code_sha256']:
            return False
        if checkpoint['sample_input_sha256']!=fixture['input.txt_sha256'] or checkpoint['sample_output_sha256']!=fixture['output.txt_sha256']:
            return False
        entries=checkpoint['edits']
        return len(entries)==3 and all(entries[k]['sample_id']==edits[k]['sample_id'] and
                                       entries[k]['code_sha256']==edits[k]['code_sha256'] for k in EDIT_TYPES)
    except (KeyError,TypeError):return False


def atomic_json(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd, tmp=tempfile.mkstemp(prefix='.'+path.stem+'_',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(obj,f,ensure_ascii=False,indent=2);f.write('\n')
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)


def execute(originals,by_original,tests,image,outdir):
    req(pilot_checker is not None,'Cannot import original pilot.check_function runner')
    req(sys.version_info[:2]==(3,12),'Use existing Python 3.12 from Task28')
    args=argparse.Namespace(image=image,**LIMITS)
    runner=pilot_checker.Runner(args)
    runner.preflight()
    req(runner.metadata['python_version'].startswith('3.12.'),'Incorrect container Python version')
    checkpoints=outdir/'checkpoints';checkpoints.mkdir(parents=True,exist_ok=True)
    print('PASS: reused original pilot Apptainer runner; Python',runner.metadata['python_version'], flush=True)
    print('PASS: limits CPU=3s, wall=8s, memory=256 MB, stdout/stderr file cap=1 MiB',flush=True)
    done=0
    for index,row in enumerate(originals,1):
        sid=row['sample_id'];fixture=tests[row['problem_id']];eds=by_original[sid]
        target=checkpoints/(sid+'.json')
        if target.exists():
            saved=json.loads(target.read_text(encoding='utf-8'))
            req(checkpoint_valid(saved,row,eds,fixture),f'Existing checkpoint is incompatible: {target}')
            done+=1
            if index % 10==0:print(f'[{index}/200] {sid} existing checkpoint reused',flush=True)
            continue
        base,bout=check_runner(runner,row['code'],fixture)
        identity,iout=check_runner(runner,row['code'],fixture)
        ctl=identity_status(base,bout,identity,iout)
        results={}
        for kind in EDIT_TYPES:
            c=eds[kind];gen=c['edit_generation_status'];status='SKIPPED';ev=None
            if gen=='CHANGED':
                ev,eout=check_runner(runner,c['code'],fixture)
                status=classify_edit(gen,ctl,base,bout,ev,eout)
            else:
                status=classify_edit(gen,ctl,base,bout,None,None)
            results[kind]={'sample_id':c['sample_id'],'code_sha256':c['code_sha256'],
                           'edit_generation_status':gen,'decision':status,'execution':ev}
        chk={'schema_version':1,'original_sample_id':sid,'original_code_sha256':row['code_sha256'],
             'problem_id':row['problem_id'],'label':row['label'],'source':row['source'],
             'sample_input_sha256':fixture['input.txt_sha256'],
             'sample_output_sha256':fixture['output.txt_sha256'],
             'baseline':base,'identity_rerun':identity,'identity_status':ctl,
             'baseline_identity_stdout_equal':bout==iout,'edits':results}
        atomic_json(target,chk);done+=1
        if index % 10==0 or index==len(originals):
            counts=dict(Counter(x['decision'] for x in results.values()))
            print(f'[{index}/200] saved {sid} control={ctl} candidate_decisions={counts}',flush=True)
    return runner.metadata


def final_outputs():
    return ['task29_validated_changed_edits.jsonl','task29_matched_failures_unverified.jsonl',
            'task29_all_candidate_checks.csv','task29_identity_controls.csv','task29_summary.json']


def finish(originals,edits,tests,manifest,outdir,metadata=None):
    paths=[outdir/n for n in final_outputs()]
    exist=[str(p) for p in paths if p.exists()]
    req(not exist,'Final Task29 output already exists; refusing overwrite: '+', '.join(exist))
    checkpoints=outdir/'checkpoints'
    chks=[]
    for row in originals:
        path=checkpoints/(row['sample_id']+'.json')
        req(path.is_file(),f'Missing checkpoint {path.name}')
        chk=json.loads(path.read_text(encoding='utf-8'))
        req(checkpoint_valid(chk,row,edits[row['sample_id']],tests[row['problem_id']]),
            'Checkpoint does not match input: '+row['sample_id'])
        chks.append(chk)
    req(len(chks)==200,'Expected 200 identity controls')
    accepted=[]; provisional=[]; checks=[]; controls=[]
    for row,chk in zip(originals,chks):
        sid=row['sample_id'];ctl=chk['identity_status']
        controls.append({'sample_id':sid,'problem_id':row['problem_id'],'source':row['source'],
                         'original_code_sha256':row['code_sha256'],'control_status':ctl,
                         'baseline_status':chk['baseline']['status'],
                         'identity_rerun_status':chk['identity_rerun']['status'],
                         'baseline_stdout_sha256':chk['baseline']['stdout_sha256'],
                         'identity_stdout_sha256':chk['identity_rerun']['stdout_sha256']})
        for kind in EDIT_TYPES:
            c=edits[sid][kind];r=chk['edits'][kind]
            d=r['decision'];details=r['execution']
            checks.append({'sample_id':c['sample_id'],'original_sample_id':sid,
                           'problem_id':row['problem_id'],'source':row['source'],
                           'label_numeric':row['label'],'edit_type':kind,
                           'generation_status':r['edit_generation_status'],
                           'decision':d,'identity_control':ctl,
                           'original_code_sha256':row['code_sha256'],
                           'edited_code_sha256':c['code_sha256'],
                           'baseline_status':chk['baseline']['status'],
                           'edited_status':details['status'] if details else 'NOT_RUN'})
            if d in ('VALIDATED_SAME_SAMPLE_OUTPUT','MATCHED_FAILURE_UNVERIFIED'):
                record={**c,'validation_status':d,'identity_control':ctl,
                        'baseline_functional_status_on_sample':chk['baseline']['status'],
                        'edited_functional_status_on_sample':details['status'],
                        'behavior_unchanged_on_sample':True,
                        'sample_input_sha256':chk['sample_input_sha256'],
                        'sample_output_sha256':chk['sample_output_sha256'],
                        'baseline_stdout_sha256':chk['baseline']['stdout_sha256'],
                        'edited_stdout_sha256':details['stdout_sha256'],
                        'validation_scope':'one CodeNet sample, exact stdout; not proof of full semantic equivalence'}
                (accepted if d=='VALIDATED_SAME_SAMPLE_OUTPUT' else provisional).append(record)
    count=Counter(c['decision'] for c in checks)
    req(sum(count.values())==600,'Expected 600 classified candidates')
    summary={'task':29,'completed_at_utc':datetime.now(timezone.utc).isoformat(),
             'source':'Task28 200 held-out evaluation programs / 600 independent candidate edits',
             'original_programs':200,'evaluation_pairs':100,
             'candidates':600,'changed_candidates':586,'unchanged_candidates':14,
             'validated_changed_edits':len(accepted),
             'matched_failure_unverified_edits':len(provisional),
             'decision_counts':dict(count),
             'by_edit_type':{k:dict(Counter(c['decision'] for c in checks if c['edit_type']==k)) for k in EDIT_TYPES},
             'by_source':{k:dict(Counter(c['decision'] for c in checks if c['source']==k)) for k in sorted({c['source'] for c in checks})},
             'identity_control_counts':dict(Counter(c['control_status'] for c in controls)),
             'retention_policy':'Primary edited subset includes only changed edits with stable, successful original+identity+edited execution and exact sample output equality, even if baseline output was wrong; matched failures separately flagged, not called validated.',
             'sample_scope':'One supplied CodeNet sample per problem; passing check does not establish equivalence for arbitrary inputs.',
             'original_code_policy':'All original programs remain in frozen Task24 dataset irrespective of functional status; Task29 does not delete or modify originals.',
             'limits':LIMITS,'runner_metadata':metadata,
             'input_hashes':{str(TASK28/n):sha((TASK28/n).read_bytes()) for n in ('task28_evaluation_originals_200.jsonl','task28_600_candidates.jsonl')},
             'test_manifest_sha256':sha((HERE/'task29_sample_manifest.json').read_bytes()),
             'detector_scoring':'NOT_RUN: Task30 only'}
    outdir.mkdir(parents=True,exist_ok=True)
    def writejsonl(path,records):
        with path.open('x',encoding='utf-8') as f:
            for r in records:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    def writecsv(path,records):
        with path.open('x',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    writejsonl(paths[0],accepted);writejsonl(paths[1],provisional)
    writecsv(paths[2],checks);writecsv(paths[3],controls)
    with paths[4].open('x',encoding='utf-8') as f:json.dump(summary,f,indent=2);f.write('\n')
    print('PASS: 200/200 original programs and identity reruns checked')
    print('PASS: 600/600 candidates classified (586 changed + 14 unchanged); calibration excluded')
    print('FINAL DECISIONS:',dict(count))
    print('PRIMARY VALIDATED CHANGED EDITS:',len(accepted))
    print('MATCHED FAILURE / UNVERIFIED (excluded from primary):',len(provisional))
    print('IDENTITY CONTROLS:',summary['identity_control_counts'])
    print('WROTE:',*[str(p) for p in paths],sep='\n  ')
    print('NEXT: Task30 is detector scoring; no detector was run here.')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preflight',action='store_true',help='Validate all inputs/fixtures without running code')
    mode.add_argument('--run',action='store_true',help='Execute safely in a Slurm CPU job, resume if interrupted')
    mode.add_argument('--finalize-only',action='store_true',help='Consolidate complete checkpoints without code execution')
    parser.add_argument('--image',type=Path,default=Path('containers/python312.sif'))
    args=parser.parse_args()
    try:
        originals,edits,tests,manifest=load_inputs()
        print('PASS: 200 verified evaluation original programs / 600 task28 candidates',flush=True)
        print('PASS: 100 CodeNet sample test pairs match SHA-256 manifest',flush=True)
        print('PASS: calibration programs excluded; all Task28 hashes and statuses verified',flush=True)
        if args.preflight:
            print('PREFLIGHT ONLY: No code executed and no outputs written.')
            return 0
        meta=None
        if args.run:
            meta=execute(originals,edits,tests,args.image,OUT)
        finish(originals,edits,tests,manifest,OUT,meta)
        return 0
    except Exception as e:
        print('TASK29 ERROR:',str(e),file=sys.stderr)
        return 2


if __name__=='__main__':sys.exit(main())
