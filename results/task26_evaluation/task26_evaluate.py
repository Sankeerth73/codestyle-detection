#!/usr/bin/env python3
"""Task 26: immutable-threshold HELD-OUT evaluation; stdlib only, no GPU.

Reads 300 verified original detector scores and Task25's locked thresholds.
Never chooses or changes thresholds; uses only 100 held-out problem pairs.
"""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path('results')
SCORES = ROOT / 'task24_main' / 'task24_verified_300_scores.csv'
REPORT24 = ROOT / 'task24_main' / 'task24_final_verification_report.json'
LOCKED = ROOT / 'task25_calibration' / 'task25_LOCKED_thresholds.json'
OUTPUT = ROOT / 'task26_evaluation'
DETECTORS = {
    'Binoculars': ('binoculars_score', 'lower'),
    'Fast-DetectGPT': ('fast_detect_gpt_score', 'higher'),
    'SemEval UniXcoder': ('semeval_score', 'higher'),
}


def check(ok, detail):
    if not ok:
        raise ValueError('STOP: ' + detail)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def auroc(scores, labels):
    # Average ranks handle tied scores. Scores are oriented so higher = AI.
    paired = sorted(zip(scores, labels))
    positive_rank_sum = 0.0
    i = 0
    while i < len(paired):
        j = i+1
        while j < len(paired) and paired[j][0] == paired[i][0]:
            j += 1
        avg_rank = ((i+1)+j)/2
        positive_rank_sum += sum(y for _, y in paired[i:j]) * avg_rank
        i = j
    p = sum(labels); n = len(labels)-p
    check(p > 0 and n > 0, 'AUROC needs positive and negative labels')
    return (positive_rank_sum - p*(p+1)/2)/(p*n)


def classification_metrics(rows, column, direction, threshold):
    scores = [float(r[column]) for r in rows]
    labels = [int(r['label']) for r in rows]
    pred = [int(s <= threshold if direction == 'lower' else s >= threshold) for s in scores]
    tp = sum(y == 1 and p == 1 for y,p in zip(labels,pred))
    tn = sum(y == 0 and p == 0 for y,p in zip(labels,pred))
    fp = sum(y == 0 and p == 1 for y,p in zip(labels,pred))
    fn = sum(y == 1 and p == 0 for y,p in zip(labels,pred))
    tpr = tp/(tp+fn)
    tnr = tn/(tn+fp)
    precision = tp/(tp+fp) if tp+fp else 0.0
    f1 = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0
    return {
        'programs': len(rows), 'pairs':len(rows)//2,
        'TP':tp,'TN':tn,'FP':fp,'FN':fn,
        'accuracy':(tp+tn)/len(rows),
        'balanced_accuracy':(tpr+tnr)/2,
        'sensitivity_TPR':tpr,'specificity_TNR':tnr,
        'precision':precision,'F1':f1,
        'AUROC':auroc([(-s if direction=='lower' else s) for s in scores],labels),
    }, pred


def main():
    for p in (SCORES, REPORT24, LOCKED):
        check(p.is_file(), 'Missing prerequisite: '+str(p))
    report = json.loads(REPORT24.read_text(encoding='utf-8'))
    lock = json.loads(LOCKED.read_text(encoding='utf-8'))
    check(report.get('programs') == 300 and report.get('detector_scores') == 900,
          'Task24 verification is not complete')
    check(lock.get('task') == '25' and lock.get('status') == 'COMPLETE'
          and lock.get('thresholds_locked') is True, 'Task25 thresholds are not locked')
    check(lock.get('input_sha256') == sha(SCORES),
          'Score CSV changed since Task25 threshold locking; do not evaluate')
    config = lock.get('detectors', [])
    check(len(config)==3 and {d['detector'] for d in config} == set(DETECTORS),
          'Expected exactly the three Task25 detectors')
    for d in config:
        col, direction = DETECTORS[d['detector']]
        check(d['score_column']==col and d['direction']==direction,
              'Detector direction/column changed: '+d['detector'])
        check(math.isfinite(float(d['threshold'])), 'Invalid locked threshold')
    with SCORES.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        check(set(['sample_id','problem_id','split','assigned_model','label','code_sha256']+
                  [v[0] for v in DETECTORS.values()]).issubset(reader.fieldnames or []),
              'Unexpected input schema')
        allrows = list(reader)
    check(len(allrows)==300 and len({r['sample_id'] for r in allrows})==300,
          'Input must contain 300 unique original samples')
    check(Counter(r['split'] for r in allrows)=={'calibration':100,'evaluation':200},
          'Input split is not 100 calibration / 200 evaluation')
    by_pid = defaultdict(list)
    for r in allrows:
        by_pid[r['problem_id']].append(r)
        check(len(r['code_sha256'])==64, 'Missing code hash for '+r['sample_id'])
        for name,(field,_) in DETECTORS.items():
            score=float(r[field])
            check(math.isfinite(score), 'Invalid '+name+' score for '+r['sample_id'])
            if field=='semeval_score':
                check(0<=score<=1, 'SemEval score out of bounds')
    check(len(by_pid)==150,'Expected 150 problem pairs')
    for pid, pair in by_pid.items():
        check(len(pair)==2 and {int(r['label']) for r in pair}=={0,1},
              'Bad human-AI pairing: '+pid)
        check(len({r['split'] for r in pair})==1 and
              len({r['assigned_model'] for r in pair})==1,
              'Assignment/split mismatch: '+pid)
        check(len({r['code_sha256'] for r in pair})==2,
              'Human and AI versions identical: '+pid)
    ev = [r for r in allrows if r['split']=='evaluation']
    check(Counter((r['assigned_model'],int(r['label'])) for r in ev)==
          {('GPT',0):50,('GPT',1):50,('Qwen',0):50,('Qwen',1):50},
          'Expected 50 GPT and 50 Qwen matched held-out pairs')
    check(len({r['problem_id'] for r in ev}) == 100,
          'Expected exactly 100 distinct evaluation problems')
    cal_pids = {r['problem_id'] for r in allrows if r['split']=='calibration'}
    check(cal_pids.isdisjoint({r['problem_id'] for r in ev}),
          'Calibration/evaluation problem overlap')

    metric_rows = []
    predictions = {r['sample_id']: dict(sample_id=r['sample_id'],problem_id=r['problem_id'],
                        assigned_model=r['assigned_model'], label=int(r['label']),
                        code_sha256=r['code_sha256']) for r in ev}
    for d in config:
        name, column, direction, threshold = d['detector'],d['score_column'],d['direction'],float(d['threshold'])
        for group, subs in [('Combined',ev),('GPT',[r for r in ev if r['assigned_model']=='GPT']),
                             ('Qwen',[r for r in ev if r['assigned_model']=='Qwen'])]:
            result, pred = classification_metrics(subs,column,direction,threshold)
            metric_rows.append({'detector':name,'subset':group,'direction':direction,
                                'locked_threshold':repr(threshold),**result})
            if group=='Combined':
                for r,p in zip(subs,pred):
                    predictions[r['sample_id']][column]=r[column]
                    predictions[r['sample_id']][column+'_predicted_AI']=p

    OUTPUT.mkdir(parents=True,exist_ok=True)
    metrics_path = OUTPUT/'task26_heldout_metrics.csv'
    columns = ['detector','subset','direction','locked_threshold','programs','pairs',
               'TP','TN','FP','FN','accuracy','balanced_accuracy','sensitivity_TPR',
               'specificity_TNR','precision','F1','AUROC']
    with metrics_path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows(metric_rows)
    pred_path = OUTPUT/'task26_heldout_predictions.csv'
    fields = ['sample_id','problem_id','assigned_model','label','code_sha256']
    for column,_ in DETECTORS.values():
        fields += [column,column+'_predicted_AI']
    with pred_path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        w.writerows(predictions[r['sample_id']] for r in ev)
    audit = {
        'task':26,'status':'COMPLETE','verified_score_csv':str(SCORES),
        'verified_score_csv_sha256':sha(SCORES),
        'locked_threshold_file':str(LOCKED),
        'locked_threshold_file_sha256':sha(LOCKED),
        'locked_thresholds_unchanged':True,'threshold_refitting':False,
        'heldout_pairs':100,'heldout_programs':200,
        'heldout_model_pairs':{'GPT':50,'Qwen':50},
        'calibration_excluded_from_metrics':True,
        'detectors':[{'name':d['detector'],'threshold':d['threshold'],
                      'direction':d['direction']} for d in config],
        'metrics_output':str(metrics_path),'predictions_output':str(pred_path),
        'notes':['Task25 thresholds fixed before evaluating held-out labels.',
                 'All held-out metrics are descriptive; CIs and significance tests reserved for Task34.',
                 'SemEval scores may saturate near 1; inspect false positives/negatives in Task27/35.',
                 'No modified-code robustness samples included in this original-code evaluation.'],
    }
    audit_path = OUTPUT/'task26_verification_report.json'
    audit_path.write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
    print('PASS: 300 original programs / 150 pairs; score file unchanged since Task25')
    print('PASS: fixed Task25 thresholds; no calibration re-fitting or evaluation leakage')
    print('PASS: 200 held-out programs / 100 problems (50 GPT pairs; 50 Qwen pairs)')
    print('Detector                 Held-out BA   AUROC    F1    FP    FN')
    for row in metric_rows:
        if row['subset']=='Combined':
            print(f"{row['detector']:<24} {row['balanced_accuracy']:>8.4f}  {row['AUROC']:>7.4f}  "
                  f"{row['F1']:>5.3f}  {row['FP']:>4}  {row['FN']:>4}")
    print('WROTE:',metrics_path)
    print('WROTE:',pred_path)
    print('WROTE:',audit_path)
    print('NEXT: Task27 baseline and GPT/Qwen subgroup comparisons')

if __name__=='__main__':
    main()
