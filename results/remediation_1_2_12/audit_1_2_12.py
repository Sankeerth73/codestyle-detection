#!/usr/bin/env python3
"""Read-only remediation audit: AST/style safety, selection sensitivity, Bonferroni CIs.

Run from codestyle-detection project root. Standard-library Python 3.12 suggested.
No detector inference, model calibration, modification of prior results, or GPU.
Bootstrap unit is the CodeNet problem (paired human + AI), stratified GPT/Qwen.
"""
import ast
import csv
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path('results/remediation_1_2_12')
O28 = Path('results/task28_edits/task28_evaluation_originals_200.jsonl')
E28 = Path('results/task28_edits/task28_600_candidates.jsonl')
CHECK29 = Path('results/task29_validation/results/task29_all_candidate_checks.csv')
CTL29 = Path('results/task29_validation/results/task29_identity_controls.csv')
P24 = Path('results/task24_main/task24_verified_300_scores.csv')
P30 = Path('results/task30_edits/task30_verified_541_scores.csv')
P34 = Path('results/task34_statistics/task34_style_edit_effects.csv')
LOCK = Path('results/task25_calibration/task25_LOCKED_thresholds.json')
KINDS = ('format','naming','comments')
DETS = {'Binoculars': ('binoculars_score','lower'),
        'Fast-DetectGPT': ('fast_detect_gpt_score','higher'),
        'SemEval UniXcoder': ('semeval_score','higher')}
REPS = 5000
SEED = 341212
FAMILY = 9


def req(cond, msg):
    if not cond: raise ValueError('STOP: ' + msg)


def records(path):
    req(path.is_file(), 'Missing prerequisite: '+str(path))
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def jl(path):
    req(path.is_file(),'Missing prerequisite: '+str(path))
    with path.open(encoding='utf-8-sig') as f:
        return [json.loads(x) for x in f if x.strip()]


def idx(rows, name='sample_id'):
    d = {r[name]:r for r in rows}
    req(len(d)==len(rows),'Duplicate '+name)
    return d


def sha_bytes(x):return hashlib.sha256(x).hexdigest()

def sha_path(p):return sha_bytes(p.read_bytes())


def num(r,k):
    x = float(r[k]); req(math.isfinite(x),'Non-finite '+k)
    return x


def orient(x, direction):return -x if direction=='lower' else x


def auc(h,a):
    """Mann Whitney rank AUROC, ties counted 0.5; high means more AI."""
    req(h and a,'Need both classes for AUROC')
    combined = sorted([(s,0) for s in h] + [(s,1) for s in a])
    rank_ai = 0.0
    n = len(combined)
    i = 0
    while i < n:
        j=i+1
        while j<n and combined[j][0]==combined[i][0]:j+=1
        rank_ai += sum(label for _,label in combined[i:j]) * ((i+1+j)/2)
        i=j
    return (rank_ai - len(a)*(len(a)+1)/2) / (len(h)*len(a))


def write_csv(name, rows):
    req(rows,'Empty output '+name)
    p=OUT/name
    with p.open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    return p


def quantile(sorted_vals,q):
    t=q*(len(sorted_vals)-1)
    lo=int(t);hi=min(lo+1,len(sorted_vals)-1)
    return sorted_vals[lo] + (t-lo)*(sorted_vals[hi]-sorted_vals[lo])


def ast_audit(originals,candidates):
    audits=[]
    for sid,c in candidates.items():
        par=c['original_sample_id'];kind=c['edit_type'];s=c['edit_generation_status']
        req(par in originals and kind in KINDS,'Unexpected candidate '+sid)
        org=originals[par]
        req(sha_bytes(org['code'].encode())==org['code_sha256'],'Original code hash mismatch '+par)
        req(sha_bytes(c['code'].encode())==c['code_sha256'],'Edit code hash mismatch '+sid)
        req(c['original_code_sha256']==org['code_sha256'],'Parent hash mismatch '+sid)
        req(s in ('CHANGED','NO_CHANGE'),'Unexpected candidate status '+sid+': '+s)
        a=ast.parse(org['code']);b=ast.parse(c['code'])
        if kind=='naming' and s=='CHANGED':
            ren=c.get('transformation',{}).get('rename_map',{})
            req(ren and len(set(ren.values()))==len(ren),'Invalid rename map '+sid)
            rev={new:old for old,new in ren.items()}
            for node in ast.walk(b):
                if isinstance(node, ast.Name) and node.id in rev:node.id=rev[node.id]
            rule='reversible_name_map_AST'
        else:
            rule='exact_AST_structure'
        equal=ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)
        audits.append({'sample_id':sid,'problem_id':org['problem_id'],'edit_type':kind,
                       'generation_status':s,'static_audit':rule,'static_AST_equivalent':int(equal),
                       'note':'AST invariance is not a proof of behavioral equivalence for all inputs'})
        req(equal,'AST audit mismatch '+sid)
    req(len(audits)==600,'Expected 600 audited candidates')
    return audits


def main():
    originals=idx(jl(O28));candidates=idx(jl(E28));checks=idx(records(CHECK29));controls=idx(records(CTL29))
    task24=idx([r for r in records(P24) if r['split']=='evaluation'])
    scored=idx(records(P30));t34=idx([r for r in records(P34) if r['generator_group']=='Combined'], 'detector|type') if False else records(P34)
    lock=json.loads(LOCK.read_text(encoding='utf-8'))
    req(lock['status']=='COMPLETE' and lock['thresholds_locked']==True,'Thresholds are not locked')
    req(lock['input_sha256']==sha_path(P24),'Task25 locked source hash differs')
    req(len(originals)==len(task24)==len(controls)==200 and len(candidates)==len(checks)==600 and len(scored)==541,
        'Incorrect source row counts')
    for oid,r in originals.items():
        req(oid in task24 and task24[oid]['code_sha256']==r['code_sha256'],'Task24 original hash mismatch '+oid)
        req(controls[oid]['original_code_sha256']==r['code_sha256'],'Task29 control hash mismatch '+oid)
    for sid,r in candidates.items():
        req(sid in checks and checks[sid]['edited_code_sha256']==r['code_sha256'],'Task29 edited hash mismatch '+sid)
        if sid in scored:
            req(scored[sid]['edit_code_sha256']==r['code_sha256'] and
                scored[sid]['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT', 'Task30 source/status mismatch '+sid)
    req(len({r['problem_id'] for r in originals.values()})==100,'Expected 100 evaluation problems')
    pairs=defaultdict(dict);group={}
    for sid,r in originals.items():
        pid=r['problem_id'];label=int(r['label']);req(label not in pairs[pid],'Duplicate class '+pid)
        pairs[pid][label]=sid
        group[pid]=task24[sid]['assigned_model']
    req(len(pairs)==100 and all(set(d)=={0,1} for d in pairs.values()), 'Incomplete problem pairs')
    req(Counter(group.values())=={'GPT':50,'Qwen':50}, 'GPT/Qwen split mismatch')
    for name,(col,direction) in DETS.items():
        cfg=next(r for r in lock['detectors'] if r['detector']==name)
        req(cfg['score_column']==col and cfg['direction']==direction,'Detector config mismatch')

    static=ast_audit(originals,candidates)
    OUT.mkdir(parents=True,exist_ok=True)
    write_csv('static_AST_audit_600.csv',static)
    decisions=Counter(r['decision'] for r in checks.values())
    statuscounts=Counter(r['control_status'] for r in controls.values())
    req(decisions['VALIDATED_SAME_SAMPLE_OUTPUT']==541 and len(scored)==541, 'Primary validated sample count changed')
    req(sum(decisions.values())==600,'Missing candidate decisions')
    print('PASS: 600/600 independent AST invariance checks; 541 accepted edits remain frozen',flush=True)
    print('TASK29 DECISIONS:',dict(decisions),flush=True)
    print('IDENTITY CONTROLS:',dict(statuscounts),flush=True)

    # Problem-selection analysis by edit type, retain edits changed+validated
    # and unchanged candidates as zero-change identity controls on successful parents.
    audit_sel=[]; edit_stats=[]; primary=[];family=[]
    full_pids=sorted(pairs)
    def get_score(oid,col,kind=None):
        if kind is None:return num(task24[oid],col)
        sid=oid+'_'+kind
        c=candidates[sid];dec=checks[sid]['decision']
        if dec=='UNCHANGED':return num(task24[oid],col)
        req(dec=='VALIDATED_SAME_SAMPLE_OUTPUT' and sid in scored,'No valid sensitivity score '+sid)
        return num(scored[sid],col)

    for kind in KINDS:
        # Kept changed edits require both classes edited and behavior validated.
        selected=[];successful=[]
        for pid in full_pids:
            h,a=pairs[pid][0],pairs[pid][1]
            dh,da=checks[h+'_'+kind]['decision'],checks[a+'_'+kind]['decision']
            if dh==da=='VALIDATED_SAME_SAMPLE_OUTPUT':selected.append(pid)
            if dh in ('UNCHANGED','VALIDATED_SAME_SAMPLE_OUTPUT') and da in ('UNCHANGED','VALIDATED_SAME_SAMPLE_OUTPUT') \
                and controls[h]['control_status']=='STABLE_SUCCESS' and controls[a]['control_status']=='STABLE_SUCCESS':
                successful.append(pid)
        req(len(selected) in (78,79,85) and len(successful)>=len(selected),'Unexpected matched sample count '+kind)
        for pid in full_pids:
            h,a=pairs[pid][0],pairs[pid][1]
            audit_sel.append({'edit_type':kind,'problem_id':pid,'assigned_model':group[pid],
                              'human_status':checks[h+'_'+kind]['decision'],
                              'AI_status':checks[a+'_'+kind]['decision'],
                              'primary_matched':int(pid in selected),
                              'sensitivity_matched_including_unchanged':int(pid in successful)})
        for name,(col,direction) in DETS.items():
            def scores(pids,stage):
                human=[orient(get_score(pairs[p][0],col,kind if stage=='sensitivity' else (kind if stage=='edited' else None)),direction) for p in pids]
                ai=[orient(get_score(pairs[p][1],col,kind if stage=='sensitivity' else (kind if stage=='edited' else None)),direction) for p in pids]
                return auc(human,ai)
            old=scores(selected,'original');edited=scores(selected,'edited')
            sens_orig=scores(successful,'original');sens_edit=scores(successful,'sensitivity')
            allorig=scores(full_pids,'original')
            prev=next(r for r in t34 if r['generator_group']=='Combined' and r['detector']==name and r['edit_type']==kind)
            req(len(selected)==int(prev['matched_problem_pairs']), 'Task34 matched subset count mismatch')
            req(abs((edited-old)-num(prev,'edited_minus_original_AUROC_delta'))<1e-8,
                'Task34 point estimate mismatch '+name+'/'+kind)
            edit_stats.append({'detector':name,'edit_type':kind,'primary_pairs':len(selected),
                               'sensitivity_pairs':len(successful),'full_pairs':100,
                               'primary_original_AUROC':old,'primary_edited_AUROC':edited,
                               'primary_AUROC_change':edited-old,
                               'sensitivity_original_AUROC':sens_orig,'sensitivity_edited_AUROC':sens_edit,
                               'sensitivity_AUROC_change':sens_edit-sens_orig,
                               'all100_original_AUROC':allorig,
                               'selection_baseline_AUROC_difference':old-allorig})
            primary.append((name,kind,selected,col,direction,old,edited))
    write_csv('selection_by_problem_and_edit.csv',audit_sel)
    write_csv('selection_sensitivity_comparisons.csv',edit_stats)
    print('PASS: primary matched effects agree with Task34; unchanged-edit sensitivity quantified',flush=True)

    # 9 primary comparisons (3 detectors x 3 edit types), 99.444...% CIs for FWER<=0.05.
    # Stratified *problem-pair* bootstrap; original and edited views resampled together.
    rng=random.Random(SEED)
    for kind in KINDS:
        entries=[r for r in primary if r[1]==kind]
        ids=entries[0][2]
        req(all(e[2]==ids for e in entries),'Detector-specific matched subsets unexpectedly differ')
        strats={k:[p for p in ids if group[p]==k] for k in ('GPT','Qwen')}
        req(all(strats.values()), 'Missing generator stratum for '+kind)
        arrays={}
        for name,k,_,col,direction,old,edited in entries:
            arrays[name]={}
            for which in ('original','edited'):
                arrays[name][which]={lab:[orient(get_score(pairs[pid][lab],col,k if which=='edited' else None),direction)
                                       for pid in ids] for lab in (0,1)}
        indices={p:i for i,p in enumerate(ids)}
        diffs={name:[] for name in DETS}
        for rep in range(REPS):
            picks=[]
            for k in ('GPT','Qwen'):
                arr=strats[k]
                picks.extend(indices[arr[rng.randrange(len(arr))]] for _ in arr)
            for name in DETS:
                data=arrays[name]
                def a_for(stage):
                    h=[data[stage][0][i] for i in picks]
                    a=[data[stage][1][i] for i in picks]
                    return auc(h,a)
                diffs[name].append(a_for('edited')-a_for('original'))
        for name,k,_,col,direction,old,edited in entries:
            boot=sorted(diffs[name]);alpha=.05/FAMILY
            lo=quantile(boot,alpha/2);hi=quantile(boot,1-alpha/2)
            family.append({'detector':name,'edit_type':kind,'matched_problem_pairs':len(ids),
                           'point_AUROC_change':edited-old,
                           'original_95_CI_low':next(float(r['edited_minus_original_AUROC_delta_CI_low']) for r in t34 if r['detector']==name and r['edit_type']==kind and r['generator_group']=='Combined'),
                           'original_95_CI_high':next(float(r['edited_minus_original_AUROC_delta_CI_high']) for r in t34 if r['detector']==name and r['edit_type']==kind and r['generator_group']=='Combined'),
                           'Bonferroni_99_444_CI_low':lo,'Bonferroni_99_444_CI_high':hi,
                           'FWER_CI_excludes_zero':int(lo>0 or hi<0)})
    write_csv('bonferroni_primary_nine_AUROC.csv',family)
    family.sort(key=lambda r:(r['detector'],r['edit_type']))
    n_supported=sum(r['FWER_CI_excludes_zero'] for r in family)
    lines=['# Improvements for limitations 1, 2 and 12','',
           'This is a *read-only supplemental audit*, not a replacement of the frozen primary analyses.','',
           '## 1. Functional-equivalence evidence','',
           '- The existing Task28 transformation was independently audited on all 600 candidates using AST structural checks (including reverse-mapped variable renames).',
           '- Formatting and comment changes preserve the parsed syntax tree; naming changes recover the original AST after reversing the recorded variable-renaming map.',
           '- **This is stronger static evidence, not proof of full semantic equivalence.** Python dynamic behavior, introspection and uncovered inputs remain possible limits.',
           '- Task29 still uses only one CodeNet sample per problem. Additional independent, valid input/output fixtures and sandboxed execution are needed before claiming broader behavioral validation.','',
           '## 2. Selection-bias sensitivity','',
           '- Successful-parent sensitivity includes unchanged edits as zero-effect identity controls, while still excluding baseline-failure programs whose behavior was not verified.',
           '- This avoids silently treating no-change candidates as changed style edits. Original-failure exclusions remain a documented limitation.',
           '',
           '| Detector | Edit | Primary pairs | Primary delta AUROC | Sensitivity pairs | Sensitivity delta AUROC | Selected baseline AUROC minus all-100 baseline |',
           '|---|---|---:|---:|---:|---:|---:|']
    for r in edit_stats:
        lines.append(f"| {r['detector']} | {r['edit_type']} | {r['primary_pairs']} | {r['primary_AUROC_change']:.4f} | {r['sensitivity_pairs']} | {r['sensitivity_AUROC_change']:.4f} | {r['selection_baseline_AUROC_difference']:+.4f} |")
    lines += ['', '## 12. Multiple-comparison adjustment', '',
              f'- The **nine combined** detector-by-edit AUROC effects are treated as one primary family (3 detectors × 3 edit types).',
              f'- Recomputed **{REPS:,}** paired problem-cluster bootstrap replicates, preserving GPT/Qwen proportions. RNG seed {SEED}.',
              '- Two-sided Bonferroni simultaneous percentile intervals use 1−0.05/9 = **99.444% confidence** for each comparison (approximate familywise 95% coverage under bootstrap assumptions).',
              f'- **{n_supported}/9** Bonferroni-adjusted intervals exclude zero; prior unadjusted 95% results cannot be presented as familywise significance.',
              '- The 18 generator-subgroup comparisons and other exploratory metrics remain exploratory; do not extend corrected claims to them. This correction is conservative and does not establish causal inference.','',
              '| Detector | Edit | Change in AUROC | Adjusted interval (99.444%) | Excludes zero? |',
              '|---|---|---:|---|---|']
    for r in family:
        lines.append(f"| {r['detector']} | {r['edit_type']} | {r['point_AUROC_change']:.4f} | [{r['Bonferroni_99_444_CI_low']:.4f}, {r['Bonferroni_99_444_CI_high']:.4f}] | {'Yes' if r['FWER_CI_excludes_zero'] else 'No'} |")
    lines += ['', '## Important remaining limitations', '',
              '- Additional independent executable test inputs for each CodeNet problem are not included in this package. Do not claim universal equivalence.',
              '- The analysis cannot infer scores for the excluded behavior-unverified edits. It does not eliminate their potential selection bias.',
              '- All results are observational comparisons on non-random style transforms; the Bonferroni correction addresses multiplicity, not causality.',
              '- Earlier research outputs and Task25 thresholds must not be overwritten. Add this as an amendment to Task36 and to the manuscript limitations.','']
    (OUT/'remediation_results_summary.md').write_text('\n'.join(lines),encoding='utf-8')
    report={'status':'COMPLETE','reps':REPS,'seed':SEED,'primary_family':FAMILY,'Bonferroni_intervals_excluding_zero':n_supported,
            'ast_600_pass':True,'primary_validated_edits':len(scored),
            'decision_counts':dict(decisions),'control_status':dict(statuscounts),
            'source_sha256':{str(p):sha_path(p) for p in (O28,E28,CHECK29,CTL29,P24,P30,P34,LOCK)},
            'restriction':'Does not infer missing detector scores, change Task25 thresholds, or prove equivalence beyond sample tests.'}
    (OUT/'verification_report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('BONFERRONI-ADJUSTED COMBINED EFFECTS (9 primary tests):',flush=True)
    for r in family:
        print(f"  {r['detector']:<18} {r['edit_type']:<8} {r['point_AUROC_change']:+.4f} [{r['Bonferroni_99_444_CI_low']:+.4f}, {r['Bonferroni_99_444_CI_high']:+.4f}]  excludes_zero={bool(r['FWER_CI_excludes_zero'])}",flush=True)
    print(f'PASS: {n_supported}/9 survive simultaneous Bonferroni interval check',flush=True)
    print('WROTE:', OUT/'remediation_results_summary.md',flush=True)
    print('DONE: supplemental read-only audit complete; extra functional test fixtures still require separate validation.',flush=True)

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('AUDIT ERROR:',str(e),file=sys.stderr)
        sys.exit(2)
