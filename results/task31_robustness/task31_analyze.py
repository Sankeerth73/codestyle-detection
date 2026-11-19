#!/usr/bin/env python3
"""Task 31: paired held-out style robustness and prediction-flip analysis.

No generation, model inference, or refitting. Uses verified Task24/30 scores and
Task25's immutable calibration thresholds. Standard library / CPU only.
"""
import csv
import hashlib
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path('results/task31_robustness')
P24 = Path('results/task24_main/task24_verified_300_scores.csv')
R24 = Path('results/task24_main/task24_final_verification_report.json')
LOCK = Path('results/task25_calibration/task25_LOCKED_thresholds.json')
MET26 = Path('results/task26_evaluation/task26_heldout_metrics.csv')
P30 = Path('results/task30_edits/task30_verified_541_scores.csv')
R30 = Path('results/task30_edits/task30_final_verification_report.json')
KINDS = ('format', 'naming', 'comments')
DETECTORS = {
    'Binoculars': ('binoculars_score', 'lower'),
    'Fast-DetectGPT': ('fast_detect_gpt_score', 'higher'),
    'SemEval UniXcoder': ('semeval_score', 'higher'),
}

def need(ok, msg):
    if not ok:
        raise ValueError('STOP: ' + msg)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_csv(path):
    need(path.is_file(), 'Missing prerequisite: ' + str(path))
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def read_json(path):
    need(path.is_file(), 'Missing prerequisite: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))

def indexed(rows, key='sample_id'):
    out = {r[key]: r for r in rows}
    need(len(out) == len(rows), 'Duplicate '+key+' in source file')
    return out

def finite(row, col, sid):
    try:
        x = float(row[col])
    except (KeyError, ValueError, TypeError):
        raise ValueError('STOP: Invalid '+col+' in '+sid)
    need(math.isfinite(x), 'Nonfinite score '+col+' in '+sid)
    return x

def predict(native, direction, threshold):
    return int(native <= threshold) if direction == 'lower' else int(native >= threshold)

def oriented(native, direction):
    return -native if direction == 'lower' else native

def auroc(values, labels):
    """AUROC via average ranks for ties; oriented scores high = machine."""
    need(len(values) == len(labels) and len(values) > 0, 'Invalid AUROC inputs')
    pairs = sorted(zip(values, labels))
    p, n = sum(labels), len(labels) - sum(labels)
    need(p > 0 and n > 0, 'AUROC requires both human and AI')
    psum, i = 0.0, 0
    while i < len(pairs):
        j = i + 1
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        rank = ((i + 1) + j) / 2.0
        psum += sum(y for _, y in pairs[i:j]) * rank
        i = j
    return (psum - p * (p + 1) / 2.0) / (p*n)

def metrics(items, field, direction, threshold):
    y = [int(r['label']) for r in items]
    s = [finite(r,field,r['sample_id']) for r in items]
    pred = [predict(t,direction,threshold) for t in s]
    tp = sum(a == 1 and b == 1 for a,b in zip(y,pred))
    tn = sum(a == 0 and b == 0 for a,b in zip(y,pred))
    fp = sum(a == 0 and b == 1 for a,b in zip(y,pred))
    fn = sum(a == 1 and b == 0 for a,b in zip(y,pred))
    need(tp+fn > 0 and tn+fp > 0, 'Metrics require both labels')
    tpr=tp/(tp+fn); tnr=tn/(tn+fp)
    return {'TP':tp,'TN':tn,'FP':fp,'FN':fn,
            'BA':(tpr+tnr)/2.0,
            'F1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0,
            'AUROC':auroc([oriented(t,direction) for t in s],y)}

def write_csv(path, columns, rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=columns,extrasaction='ignore')
        w.writeheader();w.writerows(rows)

def ffmt(x):
    return 'NA' if x is None else f'{x:.4f}'

def run():
    for p in (P24,R24,LOCK,MET26,P30,R30):need(p.is_file(), 'Missing '+str(p))
    rep24, rep30, lock = read_json(R24), read_json(R30), read_json(LOCK)
    need(rep24.get('programs')==300 and rep24.get('detector_scores')==900, 'Task24 final report not verified')
    need(rep30.get('task')==30 and rep30.get('validated_changed_edits')==541 and rep30.get('detector_scores')==1623,
         'Task30 final report not verified')
    need(lock.get('task')=='25' and lock.get('status')=='COMPLETE' and lock.get('thresholds_locked') is True,
         'Task25 threshold lock invalid')
    need(lock.get('input_sha256')==sha(P24),'Task24 score file changed since Task25: thresholds not safe')
    configs={d['detector']:d for d in lock.get('detectors',[])}
    need(set(configs)==set(DETECTORS),'Unexpected detector configuration')
    for name,(col,direction) in DETECTORS.items():
        cfg=configs[name]
        need(cfg.get('score_column')==col and cfg.get('direction')==direction,
             'Detector direction/score column changed: '+name)
        need(math.isfinite(float(cfg['threshold'])),'Nonfinite locked threshold '+name)

    all_originals=read_csv(P24)
    originals=indexed(all_originals)
    need(len(all_originals)==300 and Counter(r['split'] for r in all_originals)=={'calibration':100,'evaluation':200},
         'Task24 300 originals and 100/200 split mismatch')
    evaluation={sid:r for sid,r in originals.items() if r['split']=='evaluation'}
    need(Counter((r['assigned_model'],int(r['label'])) for r in evaluation.values())==
         {('GPT',0):50,('GPT',1):50,('Qwen',0):50,('Qwen',1):50}, 'Held-out original model balance mismatch')
    cal_pids={r['problem_id'] for r in all_originals if r['split']=='calibration'}
    need(cal_pids.isdisjoint({r['problem_id'] for r in evaluation.values()}), 'Calibration problem leakage')

    # Recompute Task26 summary from originals and compare with the published held-out baseline.
    baseline26={(r['detector'],r['subset']):r for r in read_csv(MET26)}
    for name,(col,direction) in DETECTORS.items():
        t=float(configs[name]['threshold'])
        for subgroup in ('Combined','GPT','Qwen'):
            data=[r for r in evaluation.values() if subgroup=='Combined' or r['assigned_model']==subgroup]
            m=metrics(data,col,direction,t)
            published=baseline26.get((name,subgroup))
            need(published is not None, 'Missing Task26 baseline '+name+' / '+subgroup)
            for expected,recorded in (('AUROC','AUROC'),('BA','balanced_accuracy'),('F1','F1')):
                need(abs(m[expected]-float(published[recorded]))<1e-8,
                     'Task26 baseline mismatch ('+name+' '+subgroup+' '+expected+')')
            for k in ('TP','TN','FP','FN'):
                need(m[k]==int(published[k]),'Task26 confusion matrix mismatch '+name+' / '+subgroup)

    raw_edits=read_csv(P30)
    need(len(raw_edits)==541, 'Task30 verified edit count != 541')
    edits=indexed(raw_edits)
    need(set(r['edit_type'] for r in edits.values())==set(KINDS),'Unknown edit type')
    need(all(r['split']=='evaluation' and r['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT'
             and r['identity_control']=='STABLE_SUCCESS' for r in edits.values()),
         'One or more edits lack validation/identity success or are calibration programs')
    need(set(r['original_sample_id'] for r in edits.values()).issubset(evaluation),
         'Task30 edit refers to non-evaluation parent')

    by_parent_type={}; source_counts=Counter(); types=Counter()
    long_rows=[]
    for sid,r in sorted(edits.items()):
        oid=r['original_sample_id']; kind=r['edit_type']; original=evaluation[oid]
        need(sid==oid+'_'+kind,'Edit ID != original ID + edit type: '+sid)
        need((oid,kind) not in by_parent_type,'Duplicate parent/type for '+oid)
        by_parent_type[(oid,kind)]=r
        need(r['problem_id']==original['problem_id'] and int(r['label'])==int(original['label']),
             'Problem/label mismatch '+sid)
        need(r['original_code_sha256']==original['code_sha256'] and
             r['edit_code_sha256']!=r['original_code_sha256'] and
             len(r['edit_code_sha256'])==64,'Edited/original hash problem '+sid)
        need(original['assigned_model'] in ('GPT','Qwen'),'Invalid assigned model '+sid)
        group=original['assigned_model']
        types[kind]+=1;source_counts[group+'_'+str(r['label'])]+=1
        for name,(col,direction) in DETECTORS.items():
            old=finite(original,col,oid);new=finite(r,col,sid)
            duplicate_old=finite(r,'original_'+col,sid)
            need(abs(duplicate_old-old)<1e-11,'Task30 copied baseline score mismatch: '+sid+'/'+name)
            if col=='semeval_score':need(0<=new<=1,'SemEval score outside [0,1]')
            t=float(configs[name]['threshold']);y=int(r['label'])
            p0=predict(old,direction,t);p1=predict(new,direction,t)
            raw_delta=new-old;directional_delta=oriented(new,direction)-oriented(old,direction)
            change=('NO_FLIP' if p0==p1 else ('HUMAN_TO_AI' if p0==0 else 'AI_TO_HUMAN'))
            assessment=('UNCHANGED_CORRECT' if p0==p1==y else
                        'UNCHANGED_INCORRECT' if p0==p1 else
                        'CORRECT_TO_WRONG' if p0==y else 'WRONG_TO_CORRECT')
            long_rows.append({
                'detector':name,'sample_id':sid,'original_sample_id':oid,'problem_id':r['problem_id'],
                'assigned_model':group,'label':y,'edit_type':kind,
                'original_code_sha256':r['original_code_sha256'],'edited_code_sha256':r['edit_code_sha256'],
                'direction':direction,'locked_threshold':repr(t),
                'original_score':repr(old),'edited_score':repr(new),
                'native_score_delta':raw_delta,'ai_oriented_score_delta':directional_delta,
                'absolute_native_score_delta':abs(raw_delta),
                'original_prediction':p0,'edited_prediction':p1,
                'prediction_flipped':int(p0!=p1),'flip_direction':change,
                'correctness_change':assessment})
    need(Counter(types)==Counter({'format':types['format'],'naming':types['naming'],'comments':types['comments']}) and sum(types.values())==541,
         'Edit type counts not complete')
    need(len(long_rows)==1623,'Expected exactly 1623 paired detector comparisons')

    # Descriptive counts over all validated edits, retaining repeated parent dependence.
    flip_rows=[]
    for name in DETECTORS:
        for kind in ('All',)+KINDS:
            for group in ('Combined','GPT','Qwen'):
                a=[r for r in long_rows if r['detector']==name and (kind=='All' or r['edit_type']==kind)
                   and (group=='Combined' or r['assigned_model']==group)]
                need(len(a)>0,'Unexpected empty flip stratum '+name+kind+group)
                counts=Counter(r['flip_direction'] for r in a)
                correctness=Counter(r['correctness_change'] for r in a)
                deltas=[float(r['ai_oriented_score_delta']) for r in a]
                absd=[abs(float(r['native_score_delta'])) for r in a]
                flips=counts['HUMAN_TO_AI']+counts['AI_TO_HUMAN']
                flip_rows.append({'detector':name,'edit_type':kind,'generator_group':group,'edits':len(a),
                    'unique_original_programs':len({r['original_sample_id'] for r in a}),
                    'flips':flips,'flip_rate':flips/len(a),
                    'human_to_AI':counts['HUMAN_TO_AI'],'AI_to_human':counts['AI_TO_HUMAN'],
                    'correct_to_wrong':correctness['CORRECT_TO_WRONG'],
                    'wrong_to_correct':correctness['WRONG_TO_CORRECT'],
                    'unchanged_correct':correctness['UNCHANGED_CORRECT'],
                    'unchanged_incorrect':correctness['UNCHANGED_INCORRECT'],
                    'mean_abs_native_delta':statistics.mean(absd),
                    'median_abs_native_delta':statistics.median(absd),
                    'mean_AI_oriented_delta':statistics.mean(deltas)})

    # Fair AUROC and BA comparisons: require BOTH edited human and AI for a
    # problem/edit-type; score the SAME original programs and their matching edits.
    matched=[]
    audit=[]
    for kind in KINDS:
        for group in ('Combined','GPT','Qwen'):
            eligible=[]
            pids=sorted({r['problem_id'] for r in evaluation.values()
                         if group=='Combined' or r['assigned_model']==group})
            for pid in pids:
                orig_pair=[r for r in evaluation.values() if r['problem_id']==pid]
                need(len(orig_pair)==2 and {int(r['label']) for r in orig_pair}=={0,1},
                     'Invalid matched original pair '+pid)
                if all((r['sample_id'],kind) in by_parent_type for r in orig_pair):
                    orig_pair.sort(key=lambda z:int(z['label']))
                    pair_edits=[by_parent_type[(r['sample_id'],kind)] for r in orig_pair]
                    eligible.append((pid,orig_pair,pair_edits))
            need(eligible,'No complete matched problems in '+kind+'/'+group)
            orig_set=[r for _,ors,_ in eligible for r in ors]
            edit_set=[r for _,_,ers in eligible for r in ers]
            # Both sets have balanced positives/negatives, with exactly the
            # same parent IDs and problem composition.
            need(len(orig_set)==len(edit_set)==2*len(eligible),'Matched lengths differ')
            need(sum(int(r['label']) for r in orig_set)==len(eligible), 'Matched original labels imbalanced')
            need(sum(int(r['label']) for r in edit_set)==len(eligible),'Matched edited labels imbalanced')
            need(len({p for p,_,_ in eligible})==len(eligible),'Duplicated problem in matched analysis')
            matched.append({'edit_type':kind,'generator_group':group,'pairs':len(eligible),
                            'originals_and_edits_each':len(orig_set)})
            audit.extend({'edit_type':kind,'generator_group':group,'problem_id':pid,
                          'human_original_id':ors[0]['sample_id'],'AI_original_id':ors[1]['sample_id'],
                          'human_edit_id':ers[0]['sample_id'],'AI_edit_id':ers[1]['sample_id']}
                         for pid,ors,ers in eligible)

    auroc_rows=[]
    for x in matched:
        kind,group=x['edit_type'],x['generator_group']
        pids={r['problem_id'] for r in audit if r['edit_type']==kind and r['generator_group']==group}
        orig_selected=[r for r in evaluation.values() if r['problem_id'] in pids]
        orig_selected.sort(key=lambda r:r['sample_id'])
        edit_selected=[by_parent_type[(r['sample_id'],kind)] for r in orig_selected]
        need(len(orig_selected)==2*x['pairs'],'Problem selection mismatch')
        for name,(col,direction) in DETECTORS.items():
            threshold=float(configs[name]['threshold'])
            original_metric=metrics(orig_selected,col,direction,threshold)
            edited_metric=metrics(edit_selected,col,direction,threshold)
            auroc_rows.append({'detector':name,'edit_type':kind,'generator_group':group,
                'matched_problem_pairs':x['pairs'],'original_programs':len(orig_selected),'edited_programs':len(edit_selected),
                'baseline_AUROC_on_matched_originals':original_metric['AUROC'],
                'edited_AUROC_on_same_matched_problem_set':edited_metric['AUROC'],
                'AUROC_change_edited_minus_original':edited_metric['AUROC']-original_metric['AUROC'],
                'baseline_balanced_accuracy':original_metric['BA'],
                'edited_balanced_accuracy':edited_metric['BA'],
                'balanced_accuracy_change':edited_metric['BA']-original_metric['BA'],
                'baseline_F1':original_metric['F1'],'edited_F1':edited_metric['F1'],
                'F1_change':edited_metric['F1']-original_metric['F1'],
                'baseline_FP':original_metric['FP'],'baseline_FN':original_metric['FN'],
                'edited_FP':edited_metric['FP'],'edited_FN':edited_metric['FN']})

    BASE.mkdir(parents=True,exist_ok=True)
    input_digests={'Task24_verified_scores_sha256':sha(P24),'Task25_LOCKED_thresholds_sha256':sha(LOCK),
                   'Task26_heldout_metrics_sha256':sha(MET26),'Task30_verified_scores_sha256':sha(P30)}
    prior=BASE/'task31_verification_report.json'
    if prior.exists():
        prev=read_json(prior)
        need(prev.get('input_sha256')==input_digests,
             'Task31 output exists but input files changed: refuse silent regeneration')

    write_csv(BASE/'task31_per_edit_score_changes_and_flips.csv',list(long_rows[0]),long_rows)
    write_csv(BASE/'task31_flip_rates_by_edit_and_generator.csv',list(flip_rows[0]),flip_rows)
    write_csv(BASE/'task31_matched_auroc_balanced_accuracy.csv',list(auroc_rows[0]),auroc_rows)
    write_csv(BASE/'task31_matched_problem_pair_inventory.csv',list(audit[0]),audit)
    report={
        'task':31,'status':'COMPLETE','input_sha256':input_digests,
        'validated_edited_programs':541,'unique_edited_sample_ids':len(edits),
        'paired_detector_comparisons':len(long_rows),'edit_types':dict(types),
        'original_evaluation_programs':200,'calibration_originals_analyzed':0,
        'locked_thresholds_used':{name:{'direction':config['direction'],'threshold':config['threshold']}
                                  for name,config in configs.items()},
        'task26_heldout_metrics_reproduced':'PASS',
        'fair_AUROC_comparison':'only complete human-and-AI edited pairs, matched to identical original programs per edit type',
        'matched_pairs_by_edit_type':{kind:next(v['pairs'] for v in matched if v['edit_type']==kind and v['generator_group']=='Combined') for kind in KINDS},
        'descriptive_flip_rates_note':'Edits share original parent programs. Flip-rate rows with edit_type=All count each edit as an observation and are descriptive, not independent-study estimates.',
        'limitations':['Behavioral matching uses available CodeNet sample inputs only.',
                       'Some original programs and matched-failure edits were excluded by Task29; selection affects generalization.',
                       'Repeated modifications from the same original are correlated; cluster by original or problem for confidence intervals in Task34.',
                       'GPT and Qwen subgroups comprise different CodeNet problems; generator effect is confounded with problem selection.',
                       'Native detector scores are on different scales; do not compare absolute score changes across different detectors.',
                       'SemEval outputs can saturate near zero/one and some models truncate long code samples.',
                       'No significance claims or confidence intervals computed in Task31; Task34 is reserved for statistics.']}
    prior.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')

    lines=['# Task 31 — Style robustness results','',
           '## Design and verification','',
           '- 541 validated changed edits scored by three previously verified detectors (1,623 paired score comparisons).',
           '- Task24 original score hashes, Task25 locked thresholds, Task26 baseline metrics, and Task30 verified score hashes checked.',
           '- The 50 calibration problems are excluded; the thresholds were **not refitted**.',
           '- AUROC comparisons use only problem/edit-type strata where **both human and AI edits are validated**, and compare against exactly the same original program IDs.',
           '- AUROC deltas are **edited − original**; negative means lower discrimination.',
           '', '## Matched AUROC and balanced accuracy changes','',
           '| Detector | Edit | Group | Matched pairs | Original AUROC | Edited AUROC | Δ AUROC | Original BA | Edited BA | Δ BA |',
           '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in auroc_rows:
        lines.append(f"| {r['detector']} | {r['edit_type']} | {r['generator_group']} | {r['matched_problem_pairs']} | "
                     f"{ffmt(r['baseline_AUROC_on_matched_originals'])} | {ffmt(r['edited_AUROC_on_same_matched_problem_set'])} | "
                     f"{r['AUROC_change_edited_minus_original']:+.4f} | {ffmt(r['baseline_balanced_accuracy'])} | "
                     f"{ffmt(r['edited_balanced_accuracy'])} | {r['balanced_accuracy_change']:+.4f} |")
    lines.extend(['','## Prediction flips (descriptive; multiple edits share parents)','',
                  '| Detector | Edit | Group | Edits | Flips | Flip rate | Correct→Wrong | Wrong→Correct |',
                  '|---|---|---|---:|---:|---:|---:|---:|'])
    for r in flip_rows:
        lines.append(f"| {r['detector']} | {r['edit_type']} | {r['generator_group']} | {r['edits']} | "
                     f"{r['flips']} | {100*r['flip_rate']:.2f}% | {r['correct_to_wrong']} | {r['wrong_to_correct']} |")
    lines.extend(['','## Methodological notes','',
                  'The matched AUROC table and the all-edits flip table answer different questions. The first measures discrimination on matched human–AI problem pairs; the second counts outcomes for each individually validated edit.',
                  'The all-edits counts must **not** be treated as independent trials. Task34 should estimate uncertainty by resampling problem IDs or original program clusters, preserving the multiple edits per parent.',
                  'No conclusion about statistically significant detector differences can be drawn from these descriptive results alone.',
                  'Task29 validation checks one supplied sample and cannot prove general semantic equivalence.',
                  'GPT and Qwen use different problems, so their comparison is descriptive rather than causal.',
                  '', 'Outputs: paired per-edit detail, flip summary, matched AUROC metrics, matched-pair inventory, and verification report.',''])
    (BASE/'task31_results_summary.md').write_text('\n'.join(lines),encoding='utf-8')

    print('PASS: Task24, Task25, Task26, Task30 consistency and immutable thresholds verified')
    print('PASS: 541 validated edited programs / 1,623 paired score changes')
    print('PASS: matched human+AI problem pairs by edit type; no calibration data evaluated')
    print('Matched pairs by type:', ', '.join(f"{x['edit_type']}={x['pairs']}" for x in matched if x['generator_group']=='Combined'))
    print('COMBINED matched AUROC change (edited - original):')
    for r in auroc_rows:
        if r['generator_group']=='Combined':
            print(f"  {r['detector']:<18} {r['edit_type']:<9} n={r['matched_problem_pairs']:>3} "
                  f"AUROC {r['baseline_AUROC_on_matched_originals']:.4f} -> {r['edited_AUROC_on_same_matched_problem_set']:.4f} "
                  f"delta={r['AUROC_change_edited_minus_original']:+.4f}")
    print('COMBINED prediction flip rates (all validated edits):')
    for r in flip_rows:
        if r['generator_group']=='Combined' and r['edit_type']=='All':
            print(f"  {r['detector']:<18} {r['flips']}/{r['edits']} = {100*r['flip_rate']:.2f}%")
    print('WROTE: '+str(BASE/'task31_results_summary.md'))
    print('WROTE: '+str(BASE/'task31_matched_auroc_balanced_accuracy.csv'))
    print('WROTE: '+str(BASE/'task31_flip_rates_by_edit_and_generator.csv'))
    print('WROTE: '+str(BASE/'task31_per_edit_score_changes_and_flips.csv'))
    print('DONE: Task31; Task32 is style normalization (Task34 will handle statistical uncertainty).')

if __name__ == '__main__':
    run()
