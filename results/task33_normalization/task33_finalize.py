#!/usr/bin/env python3
"""Task33: verify GPU scores and quantify effectiveness of style normalization.

All detector thresholds remain the Task25 calibration-locked thresholds.
The primary comparison uses matched problem pairs with successful Task33
sample checks for BOTH normalized human and AI programs. No refitting.
"""
import csv, hashlib, json, math, sys
from collections import Counter
from pathlib import Path
from task33_prepare import load,check,HERE
from task33_check_behavior import main as behavior_check

sys.path.insert(0,str(Path('results/task30_edits').resolve()))
from task30_finalize import check_meta, getmeta
sys.path.insert(0,str(Path('results/task31_robustness').resolve()))
from task31_analyze import auroc, oriented, predict

P24=Path('results/task24_main/task24_verified_300_scores.csv')
P30=Path('results/task30_edits/task30_verified_541_scores.csv')
LOCK=Path('results/task25_calibration/task25_LOCKED_thresholds.json')
TASK10=Path('results/task9_gpt_pilot/task10_final_verification_report.json')
DETS={'Binoculars':('binoculars_score','lower'),
      'Fast-DetectGPT':('fast_detect_gpt_score','higher'),
      'SemEval UniXcoder':('semeval_score','higher')}
KINDS=['format','naming','comments']

def readcsv(path):
    check(path.is_file(),'Missing '+str(path))
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def indexed(rr):
    d={r['sample_id']:r for r in rr};check(len(rr)==len(d),'Duplicate sample ID');return d

def writecsv(path,records):
    check(len(records)>0,'No records to write '+str(path))
    fields=list(records[0])
    if path.exists():
        check(readcsv(path)==[{k:str(r[k]) for k in fields} for r in records], 'Existing output differs '+str(path));return
    with path.open('x',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(records)

def number(v,who):
    z=float(v);check(math.isfinite(z),'Non-finite '+who);return z

def score_metrics(rows,field,direction,threshold):
    check(len(rows)>0 and sum(int(r['label']) for r in rows)==len(rows)/2,'Not balanced matched human+AI programs')
    y=[int(r['label']) for r in rows]
    v=[number(r[field],r['sample_id']) for r in rows]
    p=[predict(s,direction,threshold) for s in v]
    tp=sum(a==1 and b==1 for a,b in zip(y,p))
    tn=sum(a==0 and b==0 for a,b in zip(y,p))
    tpr=tp/sum(y);tnr=tn/(len(y)-sum(y))
    return {'AUROC':auroc([oriented(s,direction) for s in v],y),'BA':(tpr+tnr)/2,
            'TP':tp,'TN':tn,'FP':(len(y)-sum(y))-tn,'FN':sum(y)-tp}

def main():
    originals,edits,_=load()
    behavior_check()
    report=json.loads((HERE/'task33_behavior_summary.json').read_text())
    checked=indexed(readcsv(HERE/'task33_behavior_200.csv'))
    ix_orig={r['sample_id']:r for r in originals}
    check(len(ix_orig)==len(checked)==200,'Missing normalized original')
    lock=json.loads(LOCK.read_text());check(lock['thresholds_locked'] is True,'Thresholds unlocked')
    check(hashlib.sha256(P24.read_bytes()).hexdigest()==lock['input_sha256'],'Task24 file differs from locked calibration source')
    configs={x['detector']:x for x in lock['detectors']}
    check(set(configs)==set(DETS),'Unexpected calibration detectors')
    cfg=json.loads(TASK10.read_text())['configs']
    # Verify each detector's checkpoint, tokenizer, settings, and hash-referenced input.
    allscores={};meta_checks=[]
    for num in range(1,5):
        batch=f'{num:02d}'
        inp=HERE/f'task33_shard_{batch}_inputs.jsonl'
        rr=[json.loads(t) for t in inp.read_text().splitlines() if t.strip()]
        check(len(rr)==50,'Unexpected shard size '+batch)
        expected={r['sample_id']:r for r in rr}
        path_b=HERE/f'task33_binoculars_{batch}.csv'
        path_f=HERE/f'task33_fastdetect_{batch}.csv'
        path_s=HERE/f'task33_semeval_{batch}.csv'
        check_meta(getmeta(path_b,True),getmeta(path_f),getmeta(path_s),cfg,inp,50)
        parts=[('binoculars_score',path_b,'binoculars_score'),
               ('fast_detect_gpt_score',path_f,'fast_detect_gpt_score'),
               ('semeval_score',path_s,'semeval_unixcoder_score')]
        for target,path,source_col in parts:
            rs=indexed(readcsv(path));check(set(rs)==set(expected),'Missing/extra scores '+str(path))
            for sid,row in rs.items():
                ref=expected[sid]
                check(row['code_sha256']==ref['code_sha256'] and row['problem_id']==ref['problem_id'],'Score hash/ID mismatch '+sid)
                if row.get('label') not in ('',None):check(int(row['label'])==int(ref['label']),'Label mismatch '+sid)
                if row.get('source') not in ('',None):check(row['source']==ref['source'],'Source mismatch '+sid)
                score=number(row[source_col],sid)
                if target=='semeval_score':check(0<=score<=1,'SemEval probability range '+sid)
                allscores.setdefault(sid,{})[target]=score
        meta_checks.append({'shard':batch,'originals_scored':50,'model_configs_match_task10':True})
    check(set(allscores)==set(ix_orig) and len(allscores)==200 and all(len(x)==3 for x in allscores.values()),'Incomplete final normalized scores')
    raw=indexed([r for r in readcsv(P24) if r['split']=='evaluation'])
    edited=indexed(readcsv(P30))
    check(len(raw)==200 and len(edited)==541,'Missing Task24 or Task30 scores')
    norms=[]
    for sid,r in sorted(ix_orig.items()):
        baseline=raw[sid];check(r['original_code_sha256']==baseline['code_sha256'],'Parent Task24 hash differs '+sid)
        row={'sample_id':sid,'problem_id':r['problem_id'],'assigned_model':baseline['assigned_model'],
             'label':int(r['label']),'original_code_sha256':r['original_code_sha256'],
             'normalized_code_sha256':r['normalized_code_sha256'],'behavior_decision':checked[sid]['decision']}
        row.update(allscores[sid]);norms.append(row)
    writecsv(HERE/'task33_normalized_200_verified_scores.csv',norms)
    norm_by_id=indexed(norms)
    eligible={r['sample_id'] for r in norms if r['behavior_decision']=='VALIDATED_SAME_SAMPLE_OUTPUT'}
    long=[]
    for e in sorted(edits,key=lambda x:x['sample_id']):
        sid=e['sample_id'];oid=e['original_sample_id'];q=edited[sid];orig=raw[oid];norm=norm_by_id[oid]
        check(q['original_sample_id']==oid and q['edit_code_sha256']==e['edited_code_sha256'] and q['original_code_sha256']==e['original_code_sha256'],'Raw edit mismatch '+sid)
        check(norm['normalized_code_sha256']==e['normalized_code_sha256'],'Normalized edited hash mismatch '+sid)
        for name,(field,direction) in DETS.items():
            t=number(configs[name]['threshold'],'threshold')
            check(configs[name]['direction']==direction and configs[name]['score_column']==field,'Locked detector configuration differs')
            a=number(orig[field],sid);b=number(q[field],sid);c=number(norm[field],sid)
            p0,p1,pn=(predict(x,direction,t) for x in (a,b,c))
            long.append({'detector':name,'sample_id':sid,'original_sample_id':oid,'problem_id':e['problem_id'],
                         'assigned_model':norm['assigned_model'],'label':int(e['label']),
                         'edit_type':e['edit_type'],'normalized_behavior_validated':int(oid in eligible),
                         'raw_original_score':a,'raw_edited_score':b,'normalized_original_score':c,
                         'normalized_edited_score':c,'raw_original_prediction':p0,
                         'raw_edit_prediction':p1,'normalized_original_prediction':pn,'normalized_edit_prediction':pn,
                         'raw_prediction_flip':int(p0!=p1),'normalized_prediction_flip':0,
                         'raw_to_normalized_baseline_flip':int(p0!=pn),
                         'raw_score_change':b-a,'normalized_score_change':0,
                         'threshold':t,'direction':direction})
    check(len(long)==1623,'Expected 1,623 edited comparisons')
    writecsv(HERE/'task33_per_edit_before_after_normalization.csv',long)
    bykey={(e['original_sample_id'],e['edit_type']):e for e in edits}
    bypid={}
    for r in raw.values():bypid.setdefault(r['problem_id'],[]).append(r)
    compare=[]
    for kind in KINDS:
        for group in ('Combined','GPT','Qwen'):
            complete=[]
            for pid,pair in sorted(bypid.items()):
                if group!='Combined' and pair[0]['assigned_model']!=group:continue
                check(len(pair)==2 and {int(r['label']) for r in pair}=={0,1},'Unmatched problem '+pid)
                if all((r['sample_id'],kind) in bykey and r['sample_id'] in eligible for r in pair):
                    complete.extend(sorted(pair,key=lambda x:int(x['label'])))
            if not complete:continue
            for name,(field,direction) in DETS.items():
                threshold=number(configs[name]['threshold'],'locked threshold')
                unedited=score_metrics(complete,field,direction,threshold)
                changed=score_metrics([edited[bykey[(r['sample_id'],kind)]['sample_id']] for r in complete],field,direction,threshold)
                normalized=score_metrics([norm_by_id[r['sample_id']] for r in complete],field,direction,threshold)
                compare.append({'detector':name,'edit_type':kind,'generator_group':group,'matched_problem_pairs':len(complete)//2,
                                'raw_original_AUROC':unedited['AUROC'],'raw_edited_AUROC':changed['AUROC'],
                                'raw_edit_AUROC_delta':changed['AUROC']-unedited['AUROC'],
                                'normalized_original_AUROC':normalized['AUROC'],'normalized_edited_AUROC':normalized['AUROC'],
                                'normalized_edit_AUROC_delta':0.0,
                                'raw_original_BA':unedited['BA'],'raw_edited_BA':changed['BA'],
                                'normalized_original_BA':normalized['BA'],'normalized_edited_BA':normalized['BA'],
                                'raw_original_to_normalized_original_AUROC_delta':normalized['AUROC']-unedited['AUROC']})
    check(len(compare)==27,'Expected 27 comparison strata')
    writecsv(HERE/'task33_matched_robustness_comparisons.csv',compare)
    counts=Counter(r['behavior_decision'] for r in norms)
    good_edited=sum(1 for e in edits if e['original_sample_id'] in eligible)
    rpt={'task':33,'status':'COMPLETE','normalized_originals_scored':200,'new_detector_scores':600,
         'originals_normalized_behavior_check_counts':dict(counts),'eligible_originals_for_primary':len(eligible),
         'eligible_validated_edits_for_primary':good_edited,'normalized_edits_total':541,
         'matched_comparison_rows':len(compare),'per_edit_scored_comparisons':len(long),
         'shards':meta_checks,'task25_thresholds_unchanged':True,
         'normalization_mechanism':'By construction all 541 normalized edits have byte-identical text to normalized parents; zero normalized flip or AUROC delta is structural, not evidence the detector gained accuracy.',
         'limitations':['One sample per problem tests functional preservation only on that input.',
                        'No new threshold calibration; locked thresholds from raw code may be miscalibrated for normalized code.',
                        'Matched pairs exclude any normalization cases without sample-verified behavior.',
                        'Multiple edited versions of a parent are dependent; cluster uncertainty by problem in Task34.',
                        'Canonicalization may itself alter classification performance of the originals.'],
         'input_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (P24,P30,LOCK)}}
    dest=HERE/'task33_final_verification_report.json'
    if dest.exists():check(json.loads(dest.read_text())==rpt,'Existing final report differs')
    else:dest.write_text(json.dumps(rpt,indent=2)+'\n')
    lines=['# Task 33 — Style-normalization evaluation','',
           f'- Detector scoring: **200 distinct normalized originals × 3 detectors = 600 verified scores**.',
           f'- Normalized functional behavior: **{len(eligible)}/200** sample-validated; excluded/uncertain cases: **{200-len(eligible)}**.',
           f'- Validated edited programs supported by normalized behavior: **{good_edited}/541**.','',
           'All 541 normalized edited strings equal their normalized parent strings. Consequently their normalized scores and predictions are identical to their normalized parents **by construction**. This eliminates the perturbation in the normalized representation, but does NOT prove improved classification accuracy.','',
           '## Matched held-out AUROC results (combined generator group)', '',
           '| Detector | Edit type | Pairs | Raw original | Raw edited | Normalized original = edited |',
           '|---|---|---:|---:|---:|---:|']
    for r in compare:
        if r['generator_group']=='Combined':
            lines.append(f"| {r['detector']} | {r['edit_type']} | {r['matched_problem_pairs']} | {r['raw_original_AUROC']:.4f} | {r['raw_edited_AUROC']:.4f} | {r['normalized_original_AUROC']:.4f} |")
    lines+=['','## Interpretation and caveats','',
            'Raw scores use the original Task25 thresholds; none were refit on held-out data.',
            'Normalization removes edited-versus-parent score differences because the canonical text is identical, but its absolute impact on balanced accuracy and AUROC must also be considered.',
            'Failures of normalized sample execution are omitted from primary matched-pair results and documented separately.',
            'Sample-test agreement does not prove program equivalence for arbitrary inputs.',
            'Task34 will quantify uncertainty with resampling clustered by problem, not by individual edits.','']
    text='\n'.join(lines)
    summary=HERE/'task33_results_summary.md'
    if summary.exists():check(summary.read_text()==text,'Existing summary differs')
    else:summary.write_text(text)
    print('PASS: 200 normalized originals, 600 finite scores; model configurations verified')
    print('PASS: Task25 locked thresholds, original hashes, 541 edit-to-parent mappings verified')
    print('Sample-verified normalized originals:',len(eligible),'of 200; eligible edited views:',good_edited,'of 541')
    print('MATCHED AUROC (raw orig -> raw edit -> normalized orig/edited)')
    for r in compare:
        if r['generator_group']=='Combined':
            print(f"  {r['detector']:18s} {r['edit_type']:8s} n={r['matched_problem_pairs']:2d}: {r['raw_original_AUROC']:.4f} -> {r['raw_edited_AUROC']:.4f} -> {r['normalized_original_AUROC']:.4f}")
    print('WROTE:',summary)
    print('DONE: Task33. Task34 remains statistical uncertainty analysis; do not refit thresholds.')

if __name__=='__main__':main()
