#!/usr/bin/env python3
"""Task 34: held-out problem-cluster bootstrap uncertainty analysis.

No model inference, threshold tuning, code generation, or change to original files.

Pair-level stratified nonparametric bootstrap (default 2,000 replicates),
resampling CodeNet problem IDs, retaining human/AI pair and all its style views.
Combined resampling preserves GPT/Qwen counts per matched stratum.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

BASE = Path('results/task34_statistics')
P24 = Path('results/task24_main/task24_verified_300_scores.csv')
R24 = Path('results/task24_main/task24_final_verification_report.json')
LOCK = Path('results/task25_calibration/task25_LOCKED_thresholds.json')
P26 = Path('results/task26_evaluation/task26_heldout_metrics.csv')
P30 = Path('results/task30_edits/task30_verified_541_scores.csv')
R30 = Path('results/task30_edits/task30_final_verification_report.json')
P31 = Path('results/task31_robustness/task31_matched_auroc_balanced_accuracy.csv')
F31 = Path('results/task31_robustness/task31_flip_rates_by_edit_and_generator.csv')
N33 = Path('results/task33_normalization/task33_normalized_200_verified_scores.csv')
R33 = Path('results/task33_normalization/task33_final_verification_report.json')
C33 = Path('results/task33_normalization/task33_matched_robustness_comparisons.csv')
DETS = {'Binoculars': ('binoculars_score', 'lower'),
        'Fast-DetectGPT': ('fast_detect_gpt_score', 'higher'),
        'SemEval UniXcoder': ('semeval_score', 'higher')}
KINDS = ('format', 'naming', 'comments')
GROUPS = ('Combined', 'GPT', 'Qwen')
STAGES = ('original', 'edited', 'normalized')


def ensure(condition, message):
    if not condition:
        raise ValueError('STOP: ' + message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_csv(path):
    ensure(path.is_file(), 'Missing file: ' + str(path))
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def read_json(path):
    ensure(path.is_file(), 'Missing file: ' + str(path))
    return json.loads(path.read_text(encoding='utf-8'))


def index(rows, key='sample_id'):
    d = {r[key]: r for r in rows}
    ensure(len(d) == len(rows), 'Duplicate '+key)
    return d


def num(x):
    v = float(x)
    ensure(np.isfinite(v), 'Nonfinite number')
    return v


def write_csv(path, rows):
    if not rows:
        return
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def samples_for_pids(pids, pgroup, nrep, rng):
    """Whole-problem bootstrap. Stratify by generating model where combined."""
    pids = list(pids)
    ensure(len(pids) and len(set(pids)) == len(pids), 'Invalid bootstrap problems')
    if len(pids) == 1:
        return np.zeros((nrep, 1), dtype=np.int32)
    by_group = defaultdict(list)
    for i, pid in enumerate(pids):
        by_group[pgroup[pid]].append(i)
    chunks = []
    for k in sorted(by_group):
        inds = np.asarray(by_group[k], dtype=np.int32)
        picks = rng.integers(0, len(inds), size=(nrep, len(inds)))
        chunks.append(inds[picks])
    return np.concatenate(chunks, axis=1)


def auroc_matrix(h, a):
    """AUC as mean pairwise comparison P(AI > human) + half of ties."""
    return (a[:, None] > h[None, :]).astype(np.float64) + 0.5*(a[:, None] == h[None, :])


def score_metrics(hu, ai, direction, threshold, picks=None):
    hu = np.asarray(hu, dtype=float)
    ai = np.asarray(ai, dtype=float)
    ensure(len(hu) == len(ai) and len(hu) > 1, 'Need at least two complete H/AI pairs')
    sign = -1 if direction == 'lower' else 1
    aucmat = auroc_matrix(sign*hu, sign*ai)
    ph = ((hu <= threshold) if direction == 'lower' else (hu >= threshold)).astype(np.float64)
    pa = ((ai <= threshold) if direction == 'lower' else (ai >= threshold)).astype(np.float64)
    # Human correct = 1 - ph, AI correct = pa.
    def compute(idx):
        tp = pa[idx].sum()
        fp = ph[idx].sum()
        fn = len(idx)-tp
        ba = 0.5*((tp/len(idx)) + (1-fp/len(idx)))
        f1 = (2*tp/(2*tp+fp+fn)) if 2*tp+fp+fn else 0.0
        auc = float(aucmat[np.ix_(idx, idx)].mean())
        return auc, ba, f1
    point = compute(np.arange(len(hu)))
    if picks is None:
        return np.asarray(point), None
    # Compute once per replicate, paired between all compared detectors/stages.
    b = np.asarray([compute(row) for row in picks], dtype=float)
    return np.asarray(point), b


def ci(v):
    return [float(x) for x in np.quantile(v, [0.025, 0.975])]


def record_metrics(prefix, point, reps, which=('AUROC','BA','F1')):
    out = {}
    for j, key in enumerate(('AUROC', 'BA', 'F1')):
        if key in which:
            low, high = ci(reps[:, j])
            out[f'{prefix}{key}'] = float(point[j])
            out[f'{prefix}{key}_CI_low'] = low
            out[f'{prefix}{key}_CI_high'] = high
    return out


def record_delta(prefix, lhs_point, lhs_rep, rhs_point, rhs_rep, which=('AUROC','BA')):
    # lhs - rhs, paired resampling indices identical.
    d = lhs_rep - rhs_rep
    out = {}
    for j,key in enumerate(('AUROC','BA','F1')):
        if key in which:
            low, high = ci(d[:,j])
            out[prefix+key+'_delta'] = float(lhs_point[j]-rhs_point[j])
            out[prefix+key+'_delta_CI_low'] = low
            out[prefix+key+'_delta_CI_high'] = high
            out[prefix+key+'_CI_excludes_zero'] = int(low > 0 or high < 0)
    return out


def create_data():
    for p in (P24,R24,LOCK,P26,P30,R30,P31,F31,N33,R33,C33):
        ensure(p.is_file(), 'Missing prerequisite '+str(p))
    lock, r24, r30, r33 = map(read_json, (LOCK,R24,R30,R33))
    ensure(r24.get('programs')==300 and r24.get('detector_scores')==900, 'Task24 result not verified')
    ensure(r30.get('validated_changed_edits')==541 and r30.get('detector_scores')==1623, 'Task30 result not verified')
    ensure(r33.get('status')=='COMPLETE' and r33.get('normalized_originals_scored')==200 and r33.get('new_detector_scores')==600, 'Task33 result not verified')
    ensure(lock.get('status')=='COMPLETE' and lock.get('thresholds_locked') is True, 'Task25 thresholds are not locked')
    ensure(lock['input_sha256']==digest(P24), 'Task24 original score file differs from Task25 lock')
    configs=index(lock['detectors'], 'detector')
    ensure(set(configs)==set(DETS), 'Wrong detectors')
    for name,(col,direction) in DETS.items():
        ensure(configs[name]['score_column']==col and configs[name]['direction']==direction, 'Model direction changed: '+name)
    orig_all=read_csv(P24)
    ensure(len(orig_all)==300 and Counter(r['split'] for r in orig_all)=={'evaluation':200, 'calibration':100}, 'Wrong original dataset')
    ev=index([r for r in orig_all if r['split']=='evaluation'])
    edit=index(read_csv(P30))
    norm=index(read_csv(N33))
    ensure(len(ev)==200 and len(edit)==541 and set(norm)==set(ev), 'Missing originals/edits/normalized scores')
    bypid=defaultdict(dict); pgroup={}
    for sid,r in ev.items():
        pid=r['problem_id']; label=int(r['label'])
        ensure(label in (0,1) and label not in bypid[pid], 'Invalid human/AI pair '+pid)
        bypid[pid][label]=sid
        ensure(r['assigned_model'] in ('GPT','Qwen'), 'Invalid model assignment')
        pgroup[pid]=r['assigned_model']
        ensure(norm[sid]['problem_id']==pid and int(norm[sid]['label'])==label, 'Normalized parent mismatch '+sid)
        ensure(norm[sid]['original_code_sha256']==r['code_sha256'], 'Normalized hash mismatch '+sid)
        for name,(col,_) in DETS.items():
            num(r[col]); num(norm[sid][col]);
    ensure(len(bypid)==100 and all(set(d)=={0,1} for d in bypid.values()),'Held-out 100 problem pairs invalid')
    ensure(Counter(pgroup.values())=={'GPT':50,'Qwen':50},'Incorrect model split')
    cal_pids={r['problem_id'] for r in orig_all if r['split']=='calibration'}
    ensure(not cal_pids.intersection(bypid),'Calibration problem leaked into analysis')
    edit_by_parent={}
    for sid,r in edit.items():
        oid=r['original_sample_id']; kind=r['edit_type']
        ensure(oid in ev and kind in KINDS and sid==oid+'_'+kind, 'Wrong edited id '+sid)
        ensure((oid,kind) not in edit_by_parent, 'Duplicate edit '+sid)
        edit_by_parent[oid,kind]=r
        ensure(r['problem_id']==ev[oid]['problem_id'] and int(r['label'])==int(ev[oid]['label']), 'Wrong parent label '+sid)
        ensure(r['original_code_sha256']==ev[oid]['code_sha256'], 'Edited original hash mismatch '+sid)
        ensure(r['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT' and r['identity_control']=='STABLE_SUCCESS', 'Unvalidated edit '+sid)
        for col,_ in DETS.values():
            num(r[col]); ensure(abs(num(r['original_'+col])-num(ev[oid][col])) < 1e-9, 'Original score mismatch '+sid)
    ensure(Counter(r['edit_type'] for r in edit.values())=={'format':178,'naming':178,'comments':185}, 'Wrong edit counts')
    ensure(sum(r['behavior_decision']=='VALIDATED_SAME_SAMPLE_OUTPUT' for r in norm.values())==185, 'Normalized functional validation count changed')
    for r in edit.values():
        ensure(norm[r['original_sample_id']]['behavior_decision']=='VALIDATED_SAME_SAMPLE_OUTPUT', 'Edited parent lacks behavior validation '+r['sample_id'])
    # Published Task26 baseline and Task31/Task33 matched descriptive comparisons.
    baseline={(r['detector'],r['subset']):r for r in read_csv(P26)}
    match31={(r['detector'],r['edit_type'],r['generator_group']):r for r in read_csv(P31)}
    match33={(r['detector'],r['edit_type'],r['generator_group']):r for r in read_csv(C33)}
    flips31={(r['detector'],r['edit_type'],r['generator_group']):r for r in read_csv(F31)}
    ensure(len(baseline)==9 and len(match31)==len(match33)==27 and len(flips31)==36, 'Previously published metric strata missing')
    return ev, edit, norm, bypid, pgroup, edit_by_parent, configs, baseline, match31, match33, flips31


def main():
    args=argparse.ArgumentParser(description='Problem-cluster bootstrap for AI-code detection project')
    args.add_argument('--reps',type=int,default=2000,help='Replicates (default 2000; use 5000 for polished paper)')
    args.add_argument('--seed',type=int,default=6983)
    a=args.parse_args()
    ensure(a.reps>=200 and a.reps<=20000,'Replicates must be between 200 and 20000')
    rng=np.random.default_rng(a.seed)
    (ev, edit, norm, bypid, pgroup, edits, cfg, published, published31, published33, published_flips)=create_data()
    BASE.mkdir(parents=True,exist_ok=True)
    sourcehash={str(p):digest(p) for p in (P24,LOCK,P26,P30,P31,F31,N33,R33,C33)}
    report_path=BASE/'task34_verification_report.json'
    if report_path.exists():
        prev=read_json(report_path)
        ensure(prev.get('source_sha256')==sourcehash and prev.get('replicates')==a.reps and prev.get('random_seed')==a.seed,
               'Existing Task34 outputs belong to different inputs/settings. Do not overwrite silently')

    def selected(group,kind=None):
        ids=[]
        for pid in sorted(bypid):
            if group!='Combined' and pgroup[pid]!=group: continue
            h,a_id=bypid[pid][0],bypid[pid][1]
            if kind is not None and ((h,kind) not in edits or (a_id,kind) not in edits): continue
            if kind is not None and (norm[h]['behavior_decision']!='VALIDATED_SAME_SAMPLE_OUTPUT' or norm[a_id]['behavior_decision']!='VALIDATED_SAME_SAMPLE_OUTPUT'):continue
            ids.append(pid)
        return ids

    def get_scores(pids,col,stage,kind=None):
        def get(oid):
            if stage=='original':return num(ev[oid][col])
            if stage=='normalized':return num(norm[oid][col])
            if stage=='edited':return num(edits[oid,kind][col])
            raise ValueError('Invalid stage')
        return (np.asarray([get(bypid[p][0]) for p in pids]),
                np.asarray([get(bypid[p][1]) for p in pids]))

    def all_detector_stage(pids,picks,stage,kind=None):
        result={}
        for name,(col,direction) in DETS.items():
            hu,ai=get_scores(pids,col,stage,kind)
            result[name]=score_metrics(hu,ai,direction,num(cfg[name]['threshold']),picks)
        return result

    baseline_rows=[]; comparisons=[]
    for group in GROUPS:
        pids=selected(group)
        picks=samples_for_pids(pids,pgroup,a.reps,rng)
        stats=all_detector_stage(pids,picks,'original')
        for name in DETS:
            point,reps=stats[name]
            prev=published[name,group]
            ensure(abs(point[0]-num(prev['AUROC']))<1e-10 and abs(point[1]-num(prev['balanced_accuracy']))<1e-10 and abs(point[2]-num(prev['F1']))<1e-10,
                   'Task26 reported performance mismatch '+group+'/'+name)
            baseline_rows.append({'detector':name,'generator_group':group,'problem_pairs':len(pids),
                                  **record_metrics('',point,reps)})
        for d1,d2 in [('SemEval UniXcoder','Binoculars'),('SemEval UniXcoder','Fast-DetectGPT'),('Binoculars','Fast-DetectGPT')]:
            p1,r1=stats[d1];p2,r2=stats[d2]
            comparisons.append({'detector_A':d1,'detector_B':d2,'generator_group':group,'problem_pairs':len(pids),
                                **record_delta('A_minus_B_',p1,r1,p2,r2)})

    generator_rows=[]
    base_by_det_group={(r['detector'],r['generator_group']):r for r in baseline_rows}
    # Independent subgroup bootstrap (GPT and Qwen comprise different problems).
    for name in DETS:
        pass
    # Recompute with explicit independent draws (do not infer CI for difference from separate intervals).
    for name,(col,direction) in DETS.items():
        groups={}
        for group in ('GPT','Qwen'):
            pids=selected(group)
            picks=samples_for_pids(pids,pgroup,a.reps,rng)
            hu,ai=get_scores(pids,col,'original')
            groups[group]=score_metrics(hu,ai,direction,num(cfg[name]['threshold']),picks)
        pg,rg=groups['GPT'];pq,rq=groups['Qwen']
        generator_rows.append({'detector':name,'GPT_problem_pairs':50,'Qwen_problem_pairs':50,
                               **record_delta('GPT_minus_Qwen_',pg,rg,pq,rq)})

    style=[]; normrows=[]
    for kind in KINDS:
        for group in GROUPS:
            pids=selected(group,kind)
            picks=samples_for_pids(pids,pgroup,a.reps,rng)
            orig=all_detector_stage(pids,picks,'original')
            edit_stage=all_detector_stage(pids,picks,'edited',kind)
            normalized=all_detector_stage(pids,picks,'normalized')
            for name in DETS:
                po,ro=orig[name]; pe,re=edit_stage[name];pn,rn=normalized[name]
                chk31=published31[name,kind,group]
                chk33=published33[name,kind,group]
                ensure(len(pids)==int(chk31['matched_problem_pairs'])==int(chk33['matched_problem_pairs']), 'Matched problem counts changed')
                ensure(abs(po[0]-num(chk31['baseline_AUROC_on_matched_originals']))<1e-9 and abs(pe[0]-num(chk31['edited_AUROC_on_same_matched_problem_set']))<1e-9, 'Task31 matched AUROC mismatch '+name+'/'+kind+'/'+group)
                ensure(abs(pn[0]-num(chk33['normalized_original_AUROC']))<1e-9, 'Task33 normalized AUROC mismatch '+name+'/'+kind+'/'+group)
                style.append({'detector':name,'edit_type':kind,'generator_group':group,'matched_problem_pairs':len(pids),
                              **record_delta('edited_minus_original_',pe,re,po,ro),
                              **record_metrics('original_',po,ro,('AUROC',)),
                              **record_metrics('edited_',pe,re,('AUROC',))})
                normrows.append({'detector':name,'edit_type':kind,'generator_group':group,'matched_problem_pairs':len(pids),
                                 **record_delta('normalized_minus_original_',pn,rn,po,ro),
                                 **record_delta('normalized_minus_edited_',pn,rn,pe,re),
                                 **record_metrics('normalized_',pn,rn,('AUROC','BA')),
                                 'normalized_edit_vs_normalized_parent_AUROC_delta':0.0,
                                 'normalized_edit_vs_normalized_parent_prediction_flip_rate':0.0})

    flips=[]
    # Cluster whole problems, including multiple edited variants (same parent dependence).
    for name,(col,direction) in DETS.items():
        threshold=num(cfg[name]['threshold'])
        def pred(s):return int(s<=threshold) if direction=='lower' else int(s>=threshold)
        for kind in ('All',)+KINDS:
            for group in GROUPS:
                ids=selected(group)
                problems=[]
                for pid in ids:
                    ss=[]
                    for label in (0,1):
                        oid=bypid[pid][label]
                        orig_pred=pred(num(ev[oid][col]))
                        for typ in KINDS:
                            if kind!='All' and kind!=typ:continue
                            if (oid,typ) in edits:
                                ss.append(int(pred(num(edits[oid,typ][col]))!=orig_pred))
                    if ss:problems.append((pid,len(ss),sum(ss)))
                ensure(problems,'No flip problem clusters')
                pids=[x[0] for x in problems]
                picks=samples_for_pids(pids,pgroup,a.reps,rng)
                n=np.asarray([v[1] for v in problems],dtype=float)
                f=np.asarray([v[2] for v in problems],dtype=float)
                point=float(f.sum()/n.sum())
                reps=f[picks].sum(axis=1)/n[picks].sum(axis=1)
                prior=published_flips[name,kind,group]
                ensure(int(n.sum())==int(prior['edits']) and int(f.sum())==int(prior['flips']) and abs(point-num(prior['flip_rate']))<1e-9,
                       'Task31 flip rate differs: '+name+'/'+kind+'/'+group)
                low,high=ci(reps)
                flips.append({'detector':name,'edit_type':kind,'generator_group':group,
                              'unique_problem_clusters':len(problems),'number_of_edits':int(n.sum()),'flips':int(f.sum()),
                              'raw_flip_rate':point,'raw_flip_rate_CI_low':low,'raw_flip_rate_CI_high':high,
                              'normalized_flip_rate':0.0})

    write_csv(BASE/'task34_baseline_bootstrap.csv',baseline_rows)
    write_csv(BASE/'task34_baseline_detector_comparisons.csv',comparisons)
    write_csv(BASE/'task34_generator_comparisons.csv',generator_rows)
    write_csv(BASE/'task34_style_edit_effects.csv',style)
    write_csv(BASE/'task34_normalization_effects.csv',normrows)
    write_csv(BASE/'task34_flip_rate_CIs.csv',flips)
    report={'task':34,'status':'COMPLETE','bootstrap_method':'Nonparametric percentile bootstrap, stratified by generator and clustered by CodeNet problem ID; resample complete human+AI pairs and dependent edits together.',
            'replicates':a.reps,'random_seed':a.seed,'confidence_level':0.95,'threshold_refitting':False,
            'evaluation_only':True,'calibration_used_for':'Only previously locked Task25 thresholds',
            'original_evaluation_problems':100,'original_evaluation_programs':200,'validated_edits':541,
            'normalized_originals':200,'normalized_original_behaviors_sample_verified':185,
            'baseline_rows':len(baseline_rows),'paired_detector_comparison_rows':len(comparisons),
            'generator_comparison_rows':len(generator_rows),'style_effect_rows':len(style),
            'normalization_effect_rows':len(normrows),'flip_rate_rows':len(flips),
            'source_sha256':sourcehash,
            'interpretation_notes':['Percentile CIs excluding zero are exploratory, not proof of a population-level causal effect; multiple related comparisons are reported without familywise multiplicity correction.',
               'The 541 modified programs are repeated versions of 200 originals, not 541 independent programs.',
               'Balanced accuracy and F1 use unchanged Task25 thresholds selected on unmodified calibration data; normalized code may shift their calibration.',
               'Matched AUROCs are calculated on available complete human-and-AI edit pairs; behavior/selection restrictions limit generalization.',
               'Normalized edits equal normalized parents byte for byte; zero normalized edit-vs-parent differences are guaranteed by construction, not an empirical detector improvement.',
               'GPT and Qwen use different CodeNet problems, so subgroup differences are descriptive and confounded.',
               'Some normalized originals have unverified behavior on baseline failing sample, and all sample tests are limited.' ]}
    report_path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    lines=['# Task 34 — Bootstrap uncertainty and statistical comparisons','',
           f'- **{a.reps:,}** bootstrap replicates, RNG seed **{a.seed}**; 95% percentile intervals.',
           '- Resampling unit: **CodeNet problem ID** (entire human/AI pair, with all dependent edits). Combined analyses preserve GPT/Qwen proportions.',
           '- No held-out threshold fitting; Task25 thresholds are unchanged. All analyses use held-out evaluation problems only.','',
           '## Held-out baseline uncertainty','',
           '| Detector | Group | n pairs | AUROC [95% CI] | Balanced accuracy [95% CI] | F1 [95% CI] |',
           '|---|---|---:|---|---|---|']
    def fci(r,p):return f"{r[p]:.4f} [{r[p+'_CI_low']:.4f}, {r[p+'_CI_high']:.4f}]"
    for r in baseline_rows:
        lines.append(f"| {r['detector']} | {r['generator_group']} | {r['problem_pairs']} | {fci(r,'AUROC')} | {fci(r,'BA')} | {fci(r,'F1')} |")
    lines.extend(['','## Matched style-edit AUROC changes (combined group)','',
                  '| Detector | Edit type | n matched pairs | AUROC delta, edited − original [95% CI] |',
                  '|---|---|---:|---|'])
    for r in style:
        if r['generator_group']=='Combined':
            lines.append(f"| {r['detector']} | {r['edit_type']} | {r['matched_problem_pairs']} | {fci(r,'edited_minus_original_AUROC_delta')} |")
    lines.extend(['','## Normalization AUROC changes (combined group)','',
                  '| Detector | Edit type | n pairs | Normalized − raw original AUROC [95% CI] | Normalized − raw edited AUROC [95% CI] |',
                  '|---|---|---:|---|---|'])
    for r in normrows:
        if r['generator_group']=='Combined':
            lines.append(f"| {r['detector']} | {r['edit_type']} | {r['matched_problem_pairs']} | {fci(r,'normalized_minus_original_AUROC_delta')} | {fci(r,'normalized_minus_edited_AUROC_delta')} |")
    lines.extend(['','## All-edits prediction-flip rates (clustered CI)','',
                  '| Detector | Edits | Raw flip rate [95% CI] | Normalized parent-to-edit flip rate |',
                  '|---|---:|---|---:|'])
    for r in flips:
        if r['edit_type']=='All' and r['generator_group']=='Combined':
            lines.append(f"| {r['detector']} | {r['number_of_edits']} | {100*r['raw_flip_rate']:.2f}% [{100*r['raw_flip_rate_CI_low']:.2f}%, {100*r['raw_flip_rate_CI_high']:.2f}%] | 0% by construction |")
    lines.extend(['','## Interpretation safeguards','',
                  '- Confidence intervals for **differences** are calculated directly with the **same resampled problem IDs**, rather than subtracting endpoints of independent CIs.',
                  '- Zero exclusion is an *exploratory* signal only; many correlated comparisons are reported and no multiple-testing adjustment is applied.',
                  '- GPT/Qwen model contrasts cannot identify a causal generator effect because different CodeNet problems were used.',
                  '- Normalization produced identical canonical strings for every validated edited/original pair, so zero *normalized edit-induced* differences are structurally guaranteed. Absolute AUROC may still decline.',
                  '- Normalization was applied without recalibrating thresholds, preserving the held-out evaluation protocol; threshold-dependent metrics on canonicalized input warrant caution.',
                  '- See CSV outputs for detector contrasts, generator contrasts, subgroup/style changes and BA comparisons.',''])
    (BASE/'task34_results_summary.md').write_text('\n'.join(lines),encoding='utf-8')

    print(f'PASS: Task24/25/26/30/31/33 hashes, scores, matches, and locked thresholds verified')
    print(f'PASS: 100 held-out CodeNet problem clusters; 541 dependent edits; {a.reps:,} bootstrap replicates')
    print('PASS: Clusters preserve each human/AI pair; combined groups preserve GPT/Qwen allocation')
    print('COMBINED 95% bootstrap AUROC CIs:')
    for r in baseline_rows:
        if r['generator_group']=='Combined': print(f"  {r['detector']:<18} {fci(r,'AUROC')}")
    print('EDITED minus ORIGINAL matched AUROC [95% CI]:')
    for r in style:
        if r['generator_group']=='Combined':print(f"  {r['detector']:<18} {r['edit_type']:<8} {fci(r,'edited_minus_original_AUROC_delta')}")
    print('WROTE:',BASE/'task34_results_summary.md')
    print('WROTE:',BASE/'task34_verification_report.json')
    print('DONE: Task34. Next: Task35 investigation and limitations audit.')

if __name__=='__main__':
    main()
