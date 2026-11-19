#!/usr/bin/env python3
"""Task 30 preflight: verified Task29 validated edits only. Standard-library CPU script."""
import csv, hashlib, json
from pathlib import Path
from collections import Counter

BASE=Path('results/task30_edits')
T29=Path('results/task29_validation/results')
T28=Path('results/task28_edits')
T24=Path('results/task24_main')
EDIT_TYPES={'format','naming','comments'}

def require(ok, msg):
    if not ok: raise ValueError('STOP: '+msg)

def sha(data):return hashlib.sha256(data).hexdigest()
def rows(path):
    require(path.is_file(), 'missing '+str(path))
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]
def csv_rows(path):
    require(path.is_file(),'missing '+str(path))
    with path.open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def indexed(items,key='sample_id'):
    result={r[key]:r for r in items}
    require(len(result)==len(items),'duplicate IDs in '+key)
    return result

def collect():
    originals=indexed(rows(T28/'task28_evaluation_originals_200.jsonl'))
    candidates=indexed(rows(T28/'task28_600_candidates.jsonl'))
    validated=rows(T29/'task29_validated_changed_edits.jsonl')
    unverified=rows(T29/'task29_matched_failures_unverified.jsonl')
    checks=indexed(csv_rows(T29/'task29_all_candidate_checks.csv'))
    identity=csv_rows(T29/'task29_identity_controls.csv')
    summary=json.loads((T29/'task29_summary.json').read_text(encoding='utf-8'))
    baseline=indexed(csv_rows(T24/'task24_verified_300_scores.csv'))
    canon=indexed(rows(T24/'canonical_300_scoring_inputs.jsonl'))
    require(len(originals)==200 and len(candidates)==600 and len(checks)==600,'Task28 original/candidate count wrong')
    require(len(validated)==541 and len(unverified)==45,'Task29 541/45 count changed')
    require(len(identity)==200,'Task29 200 identity controls missing')
    require(summary['validated_changed_edits']==541 and summary['matched_failure_unverified_edits']==45 and summary['unchanged_candidates']==14,'Task29 summary counts mismatch')
    require(Counter(x['control_status'] for x in identity)=={'STABLE_SUCCESS':185,'MATCHED_FAILURE_UNVERIFIED':15},'Identity summary differs from completed Task29 log')
    require(len(baseline)==len(canon)==300, 'Task24 final baseline missing or invalid')
    require(set(originals)=={r['sample_id'] for r in canon.values() if r['split']=='evaluation'},'Evaluation original ID mismatch')
    for sid,orig in originals.items():
        require(sid in canon and orig['code_sha256']==canon[sid]['code_sha256'] and orig['code']==canon[sid]['code'], 'Task28 original differs from frozen Task24: '+sid)
        require(sid in baseline and baseline[sid]['code_sha256']==orig['code_sha256'] and baseline[sid]['split']=='evaluation','Task24 baseline mismatch: '+sid)
    valid_ids=set()
    clean=[]
    for r in validated:
        sid=r['sample_id']; oid=r['original_sample_id']; kind=r['edit_type']
        require(sid not in valid_ids and sid in candidates and sid in checks,'duplicate/unknown validated edit '+sid)
        valid_ids.add(sid)
        o=originals[oid]; c=candidates[sid]; k=checks[sid]
        require(kind in EDIT_TYPES and sid==oid+'_'+kind,'Invalid edit ID/type: '+sid)
        require(o['split']=='evaluation' and r['split']=='evaluation' and r['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT' and r['identity_control']=='STABLE_SUCCESS','Nonvalidated or calibration edit: '+sid)
        require(r['edit_generation_status']=='CHANGED' and c['edit_generation_status']=='CHANGED' and k['decision']=='VALIDATED_SAME_SAMPLE_OUTPUT','Generation/check decision mismatch: '+sid)
        require(r['code']==c['code'] and r['code_sha256']==c['code_sha256'] and sha(r['code'].encode('utf-8'))==r['code_sha256'],'Edited code hash mismatch: '+sid)
        require(r['original_code_sha256']==o['code_sha256']==c['original_code_sha256'] and r['code_sha256']!=o['code_sha256'],'Parent hash mismatch/no edit: '+sid)
        require(int(r['label_numeric'])==int(o['label']) and r['source']==o['source'] and r['problem_id']==o['problem_id'],'Source/label/prob mismatch: '+sid)
        require(k['original_sample_id']==oid and k['original_code_sha256']==o['code_sha256'] and k['edited_code_sha256']==r['code_sha256'],'Task29 candidate log mismatch: '+sid)
        require(r['baseline_stdout_sha256']==r['edited_stdout_sha256'],'Task29 observable output mismatch: '+sid)
        clean.append({**r,'label':int(o['label']),'split':'evaluation'})
    require({r['sample_id'] for r in unverified}.isdisjoint(valid_ids),'Unverified edits included')
    require(Counter(x['decision'] for x in checks.values())=={'VALIDATED_SAME_SAMPLE_OUTPUT':541,'MATCHED_FAILURE_UNVERIFIED':45,'UNCHANGED':14},'Task29 decisions differ from approved work')
    require(len({r['sample_id'] for r in clean})==541,'Incorrect clean count')
    return sorted(clean,key=lambda z:z['sample_id']),baseline,summary

def main():
    BASE.mkdir(parents=True,exist_ok=True)
    clean,_,summary=collect()
    shards=[clean[i:i+91] for i in range(0,541,91)]
    require(len(shards)==6 and sum(len(z) for z in shards)==541,'Invalid shard allocation')
    shard_meta=[]
    for num,chunk in enumerate(shards,1):
        p=BASE/f'task30_shard_{num:02d}_inputs.jsonl'
        content=''.join(json.dumps(z,ensure_ascii=False)+'\n' for z in chunk)
        if p.exists():require(p.read_text(encoding='utf-8')==content,'Previously prepared shard differs; refuse overwrite '+str(p))
        else:p.write_text(content,encoding='utf-8')
        shard_meta.append({'shard':num,'programs':len(chunk),'sha256':sha(p.read_bytes())})
    report={'status':'PREPARED_AND_VERIFIED','originals':200,'candidates':600,'validated_changed_edits':541,'excluded_unverified':45,'excluded_unchanged':14,'candidate_sources':dict(Counter(x['source'] for x in clean)),'edits_by_type':dict(Counter(x['edit_type'] for x in clean)),'shards':shard_meta,'method':'exact Task24 detector settings, held-out validated code only; comparison metrics deferred to Task31','task29_summary_sha256':sha((T29/'task29_summary.json').read_bytes())}
    dest=BASE/'task30_preparation_report.json'
    if dest.exists():require(json.loads(dest.read_text(encoding='utf-8'))==report,'Previously prepared report changed; STOP')
    else:dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('PASS: 200 original held-out programs and Task24 score/hash references verified')
    print('PASS: 541 Task29 validated changed edits; 45 matched failures and 14 unchanged excluded')
    print('PASS: calibration excluded; exact original and edited code hashes checked')
    print('PASS: Task29 identity controls, all 600 decisions and test stdout hashes crosschecked')
    print('PREPARED: 6 GPU scoring shards = '+', '.join(str(z['programs']) for z in shard_meta))
    print('NEXT: sbatch results/task30_edits/task30_score_all.sbatch')

if __name__=='__main__':main()
