#!/usr/bin/env python3
"""Task 33 preflight: validate Task 32 canonical program evidence and calibration protections."""
import csv, hashlib, json
from pathlib import Path
from collections import Counter

T32=Path('results/task32_normalization')
T29=Path('results/task29_validation')
T28=Path('results/task28_edits')
T30=Path('results/task30_edits')
HERE=Path('results/task33_normalization')

def check(ok,msg):
    if not ok:raise ValueError('STOP: '+msg)
def sha(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()
def readj(path):
    check(path.is_file(),'Missing '+str(path))
    return [json.loads(z) for z in path.read_text(encoding='utf-8-sig').splitlines() if z.strip()]

def load():
    originals=readj(T32/'task32_normalized_originals_200.jsonl')
    edits=readj(T32/'task32_normalized_validated_edits_541.jsonl')
    parents=readj(T28/'task28_evaluation_originals_200.jsonl')
    parent_index={r['sample_id']:r for r in parents}
    ix={r['sample_id']:r for r in originals}
    check(len(ix)==len(parents)==len(originals)==200, 'Expected 200 unique original programs')
    check(len({r['problem_id'] for r in originals})==100,'Expected 100 evaluation problem pairs')
    check(Counter(int(r['label']) for r in originals)=={0:100,1:100},'Original label balance changed')
    for r in originals:
        sid=r['sample_id']; check(sid in parent_index,'Unknown parent '+sid)
        p=parent_index[sid]
        check(r['split']==p['split']=='evaluation' and r['problem_id']==p['problem_id'] and int(r['label'])==int(p['label']),'Parent label/split mismatch '+sid)
        check(p['code_sha256']==r['original_code_sha256']==sha(p['code']),'Original hash mismatch '+sid)
        check(sha(r['normalized_code'])==r['normalized_code_sha256'],'Normalized hash mismatch '+sid)
    check(len(edits)==541 and len({r['sample_id'] for r in edits})==541,'Expected 541 unique normalized edits')
    valid_edits={r['sample_id']:r for r in readj(T29/'results/task29_validated_changed_edits.jsonl')}
    check(set(valid_edits)=={r['sample_id'] for r in edits},'Task29 validated edit inventory changed')
    by_kind=Counter()
    for r in edits:
        sid=r['sample_id'];p=ix.get(r['original_sample_id']);v=valid_edits.get(sid)
        check(p is not None and v is not None,'Missing edit parent/source '+sid)
        check(r['problem_id']==p['problem_id'] and int(r['label'])==int(p['label']) and r['split']=='evaluation','Edit label/split mismatch '+sid)
        check(r['edit_type'] in {'format','naming','comments'} and r['sample_id']==p['sample_id']+'_'+r['edit_type'],'Edit naming mismatch '+sid)
        check(r['normalized_matches_parent'] is True and r['normalized_parent_sha256']==p['normalized_code_sha256']==r['normalized_code_sha256'],'Edit did not normalize identically '+sid)
        check(r['normalized_code']==p['normalized_code'] and sha(r['normalized_code'])==r['normalized_code_sha256'],'Normalized text mismatch '+sid)
        check(v['code_sha256']==r['edited_code_sha256'] and v['original_code_sha256']==p['original_code_sha256'],'Input edit hash mismatch '+sid)
        check(v['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT' and v['identity_control']=='STABLE_SUCCESS','Invalid Task29 edit '+sid)
        by_kind[r['edit_type']]+=1
    with (T30/'task30_verified_541_scores.csv').open(newline='',encoding='utf-8-sig') as f: scored=list(csv.DictReader(f))
    check(len(scored)==541 and {r['sample_id'] for r in scored}==set(valid_edits),'Task30 score inventory differs')
    check(all(r['edit_code_sha256']==valid_edits[r['sample_id']]['code_sha256'] for r in scored),'Task30 hash mismatch')
    lock=Path('results/task25_calibration/task25_LOCKED_thresholds.json')
    check(lock.is_file() and json.loads(lock.read_text())['thresholds_locked'] is True, 'Missing locked Task25 thresholds')
    manifest=T29/'task29_sample_manifest.json'
    check(manifest.is_file() and json.loads(manifest.read_text())['problem_count']==100,'Missing Task29 sample fixture manifest')
    for r in originals:
        ch=T29/'results/checkpoints'/ (r['sample_id']+'.json')
        check(ch.is_file(),'Missing original Task29 checkpoint '+str(ch))
        c=json.loads(ch.read_text());p=parent_index[r['sample_id']]
        check(c['original_sample_id']==p['sample_id'] and c['original_code_sha256']==p['code_sha256'],'Checkpoint hash mismatch '+r['sample_id'])
    return originals,edits,by_kind

if __name__=='__main__':
    originals,edits,by_kind=load()
    print('PASS: 200 normalized originals / 541 normalized edits; exact parent hashes and labels')
    print('PASS: all 541 normalized edits exactly match their independently normalized parent')
    print('PASS: 100 evaluation pairs, Task29 sample fixtures/checkpoints, Task30 scores; calibration excluded')
    print('Edit types:',dict(by_kind))
    print('NEXT: sbatch results/task33_normalization/task33_behavior.sbatch')
