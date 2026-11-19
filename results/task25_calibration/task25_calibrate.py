#!/usr/bin/env python3
"""Task 25: lock detector decision thresholds using CALIBRATION pairs ONLY.

No network/GPU or external dependencies. Absolutely no held-out detector scores or
held-out labels are used to choose thresholds or to report performance. Task 26
must read the locked thresholds and must not re-optimize them.
"""
import csv, hashlib, json, math, statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

INPUT = Path('results/task24_main/task24_verified_300_scores.csv')
REPORT24 = Path('results/task24_main/task24_final_verification_report.json')
OUTPUT_DIR = Path('results/task25_calibration')
DETECTORS = {
    'Binoculars': ('binoculars_score', 'lower'),
    'Fast-DetectGPT': ('fast_detect_gpt_score', 'higher'),
    'SemEval UniXcoder': ('semeval_score', 'higher'),
}
FIELDS_TO_VERIFY = ('sample_id', 'problem_id', 'split', 'assigned_model', 'label', 'code_sha256',
                    'binoculars_score', 'fast_detect_gpt_score', 'semeval_score')

def require(condition, explanation):
    if not condition:
        raise ValueError('STOP: '+explanation)

def load():
    require(INPUT.is_file(), 'Missing original scores: '+str(INPUT))
    require(REPORT24.is_file(), 'Missing completed Task24 verification report: '+str(REPORT24))
    report = json.loads(REPORT24.read_text(encoding='utf-8'))
    require(report.get('programs')==300 and report.get('detector_scores')==900,
            'Task24 report does not confirm 300 programs / 900 scores')
    with INPUT.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        require(set(FIELDS_TO_VERIFY).issubset(reader.fieldnames or []),
                'Unexpected input schema: '+str(reader.fieldnames))
        rows = list(reader)
    require(len(rows)==300, 'CSV must contain exactly 300 programs')
    require(len({r['sample_id'] for r in rows})==300, 'Duplicate sample IDs')
    require(Counter(r['split'] for r in rows)=={'calibration':100,'evaluation':200},
            'Unexpected calibration/evaluation split count')
    pair_index = defaultdict(list)
    for r in rows:
        require(r['sample_id'] and r['problem_id'] and len(r['code_sha256'])==64,
                'Missing identifiers/code hash')
        pair_index[r['problem_id']].append(r)
    require(len(pair_index)==150, 'Expected exactly 150 distinct problems')
    for pid, pair in pair_index.items():
        require(len(pair)==2, 'Problem does not have exactly two programs: '+pid)
        require(pair[0]['split']==pair[1]['split'], 'Split leakage within problem: '+pid)
        require({int(r['label']) for r in pair}=={0,1}, 'Not a human+AI pair: '+pid)
        require({r['assigned_model'] for r in pair} in ({'GPT'}, {'Qwen'}),
                'Model assignment mismatch: '+pid)
        require(len({r['code_sha256'] for r in pair})==2, 'Identical human/AI code: '+pid)
    require(Counter(pair[0]['split'] for pair in pair_index.values())==
            {'calibration':50, 'evaluation':100}, 'Unexpected number of problem pairs by split')
    cal=[r for r in rows if r['split']=='calibration']
    require(Counter(int(r['label']) for r in cal)=={0:50,1:50},
            'Calibration requires 50 human / 50 machine programs')
    require(Counter((r['assigned_model'],int(r['label'])) for r in cal)==
            {('GPT',0):25,('GPT',1):25,('Qwen',0):25,('Qwen',1):25},
            'Calibration requires 25 matched GPT and 25 matched Qwen problem pairs')
    for r in cal:
        for name,(field,_) in DETECTORS.items():
            try:
                score=float(r[field])
            except (ValueError,TypeError):
                raise ValueError('STOP: Non-numeric calibration score: '+name+' '+r['sample_id'])
            require(math.isfinite(score), 'Nonfinite calibration score: '+name+' '+r['sample_id'])
            if field=='semeval_score':
                require(0<=score<=1, 'Invalid SemEval probability for '+r['sample_id'])
    return cal

def metrics(pred, actual):
    tp=sum(p==1 and y==1 for p,y in zip(pred,actual))
    tn=sum(p==0 and y==0 for p,y in zip(pred,actual))
    fp=sum(p==1 and y==0 for p,y in zip(pred,actual))
    fn=sum(p==0 and y==1 for p,y in zip(pred,actual))
    tpr=tp/(tp+fn)
    tnr=tn/(tn+fp)
    precision=tp/(tp+fp) if tp+fp else 0.0
    return {'TP':tp,'TN':tn,'FP':fp,'FN':fn,
            'balanced_accuracy':(tpr+tnr)/2,
            'accuracy':(tp+tn)/len(pred),
            'sensitivity_TPR':tpr, 'specificity_TNR':tnr,
            'precision':precision,
            'F1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0}

def auc(scores, labels):
    # Mann–Whitney U statistic with average ranks for score ties.
    # Oriented scores: higher means more likely AI.
    ordered=sorted(zip(scores,labels))
    rank_sum=0.0
    i=0
    while i<len(ordered):
        j=i+1
        while j<len(ordered) and ordered[j][0]==ordered[i][0]:j+=1
        average_rank=((i+1)+j)/2
        rank_sum+=sum(y for _,y in ordered[i:j])*average_rank
        i=j
    p=sum(labels); n=len(labels)-p
    return (rank_sum-p*(p+1)/2)/(p*n)

def fit_calibration(cal, name, field, direction):
    labels=[int(r['label']) for r in cal]
    sign=-1.0 if direction=='lower' else 1.0
    scores=[sign*float(r[field]) for r in cal]
    values=sorted(set(scores))
    require(len(values)>=2, 'Cannot fit threshold on a constant score: '+name)
    # Every midpoint in the complete calibration score range is a potential
    # decision boundary. Include endpoints so predicting all-0 or all-1 is possible.
    candidates=[math.nextafter(values[0],-math.inf)]
    candidates += [(a+b)/2 for a,b in zip(values,values[1:])]
    candidates += [math.nextafter(values[-1],math.inf)]
    require(all(math.isfinite(t) for t in candidates),'Non-finite candidate threshold')
    positive_med=statistics.median(v for v,y in zip(scores,labels) if y==1)
    negative_med=statistics.median(v for v,y in zip(scores,labels) if y==0)
    center=(positive_med+negative_med)/2
    candidates_eval=[]
    for threshold in candidates:
        predicted=[int(v>=threshold) for v in scores]
        summary=metrics(predicted,labels)
        candidates_eval.append((summary['balanced_accuracy'], abs(threshold-center),threshold,summary))
    # Deterministic rule: highest balanced accuracy (Youden J); ties are
    # resolved by closest to the midpoint of class medians, then lower threshold.
    best=sorted(candidates_eval,key=lambda t:(-round(t[0],12),t[1],t[2]))[0]
    oriented_t=best[2]
    native_t=sign*oriented_t
    summary=best[3]
    return {
        'detector':name, 'score_column':field, 'direction':direction,
        'predict_AI_if':f'{field} <= {native_t:.17g}' if direction=='lower' else f'{field} >= {native_t:.17g}',
        'threshold':native_t,
        'method':'maximize calibration balanced accuracy (Youden J); ties: closest to midpoint of class medians, then lower oriented score',
        'calibration_pairs':50, 'calibration_human':50, 'calibration_AI':50,
        'calibration_AUROC':auc(scores,labels),
        'calibration_metrics':summary,
    }

def main():
    cal=load()
    output=[]
    for name,(col,direction) in DETECTORS.items():
        output.append(fit_calibration(cal,name,col,direction))
    OUTPUT_DIR.mkdir(parents=True,exist_ok=True)
    origin_digest=hashlib.sha256(INPUT.read_bytes()).hexdigest()
    cal_snapshot=sorted((r['sample_id'],r['code_sha256'],str(r['label']),r['assigned_model'],
                         *(r[col] for col,_ in DETECTORS.values())) for r in cal)
    snapshot_hash=hashlib.sha256(json.dumps(cal_snapshot,separators=(',',':')).encode()).hexdigest()
    result={
        'task':'25', 'status':'COMPLETE',
        'selection_data':'calibration only: 50 problem pairs, 100 programs',
        'heldout_policy':'evaluation labels and scores NOT used for threshold selection or threshold metrics',
        'input_file':str(INPUT), 'input_sha256':origin_digest,
        'calibration_snapshot_sha256':snapshot_hash,
        'calibration_label_counts':{'human':50,'AI':50},
        'calibration_model_pair_counts':{'GPT':25,'Qwen':25},
        'thresholds_locked':True, 'no_GPU_or_model_inference':True,
        'detectors':output,
        'notes':['Calibration performance is optimistically biased because thresholds were selected on the same subset.',
                 'Task26 must use these exact thresholds with no updates based on held-out labels.',
                 'For Binoculars, lower native score indicates more machine-like code.',
                 'Calibration includes 24 pilot pairs; do not claim this is held-out performance.'],
    }
    out_json=OUTPUT_DIR/'task25_LOCKED_thresholds.json'
    # No silently overwriting thresholds based on a changed score file.
    if out_json.exists():
        old=json.loads(out_json.read_text(encoding='utf-8'))
        require(old.get('input_sha256')==origin_digest and old.get('detectors')==output,
                'Existing locked thresholds differ. STOP: do not overwrite without explicit protocol amendment')
    else:
        out_json.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    out_csv=OUTPUT_DIR/'task25_calibration_metrics.csv'
    columns=['detector','direction','threshold','rule','calibration_AUROC','balanced_accuracy','accuracy','sensitivity_TPR','specificity_TNR','precision','F1','TP','TN','FP','FN','calibration_programs']
    with out_csv.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=columns);writer.writeheader()
        for d in output:
            m=d['calibration_metrics']
            writer.writerow(dict(detector=d['detector'],direction=d['direction'],threshold=repr(d['threshold']),
                                 rule=d['predict_AI_if'],calibration_AUROC=f"{d['calibration_AUROC']:.6f}",
                                 calibration_programs=100,
                                 **{k:m[k] for k in columns if k in m}))
    print('PASS: Task24 final verified CSV and report exist; 300 original records, 150 complete pairs')
    print('PASS: Only 100 calibration programs / 50 pairs used to choose 3 detector thresholds')
    print('PASS: Evaluation scores and labels were not used to select any threshold')
    print('\nDetector                 Threshold     Direction    Calibration BA   AUROC')
    for d in output:
        print(f"{d['detector']:<24} {d['threshold']:>12.6g}  {d['direction']:<9}"
              f" {d['calibration_metrics']['balanced_accuracy']:>10.4f}   {d['calibration_AUROC']:.4f}")
    print('LOCKED:',out_json)
    print('METRICS:',out_csv)
    print('NEXT: Task 26; do not refit thresholds on evaluation data')

if __name__=='__main__':main()
