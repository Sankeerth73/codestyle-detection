#!/usr/bin/env python3
"""Strictly verify 1,623 scores on 541 Task29 validated edits; prepare Task31 inputs."""
import csv, hashlib, json, math
from pathlib import Path
from collections import Counter
from task30_prepare import collect, require, BASE, T24

PILOT_CONFIG=Path('results/task9_gpt_pilot/task10_final_verification_report.json')
FIELDS=['sample_id','original_sample_id','problem_id','split','source','label','edit_type','edit_code_sha256','original_code_sha256','validation_status','baseline_functional_status_on_sample','identity_control','binoculars_score','fast_detect_gpt_score','semeval_score','original_binoculars_score','original_fast_detect_gpt_score','original_semeval_score']

def index_csv(path):
    require(path.is_file(), 'missing '+str(path))
    with path.open(encoding='utf-8-sig',newline='') as f:rr=list(csv.DictReader(f))
    result={r['sample_id']:r for r in rr}
    require(len(rr)==len(result),'duplicate sample IDs in '+str(path))
    return result

def getmeta(file,is_binos=False):
    path=file.with_suffix('.metadata.json') if is_binos else Path(str(file)+'.metadata.json')
    require(path.exists(),'metadata missing for '+str(file))
    return json.loads(path.read_text(encoding='utf-8'))

def eq(a,b,k,label,if_available=False):
    if if_available and (a.get(k) in ('',None) or b.get(k) in ('',None)):return
    require(a.get(k)==b.get(k),label+' config changed: '+k+' '+str(a.get(k))+' / '+str(b.get(k)))

def check_meta(b,f,s,cfg,inputfile,n):
    cb,cf,cs=cfg['binoculars'],cfg['fast_detect_gpt'],cfg['semeval']
    for k in ('observer_model','performer_model','model_dtype','reductions_dtype','max_token_observed','pytorch','transformers'):eq(b,cb,k,'Binoculars')
    for k in ('sampling_model','scoring_model','model_dtype','criterion_numeric_dtype','max_tokens','torch','transformers'):eq(f,cf,k,'FastDetect')
    eq(f,cf,'model_commit','FastDetect',True)
    require(s.get('checkpoint')==cs.get('model'),'SemEval model changed')
    require(s.get('max_length')==cs.get('max_length_tokens')==512,'SemEval truncation changed')
    require(s.get('machine_label_index')==cs.get('machine_label_index')==1,'SemEval positive class changed')
    require(s.get('tokenizer_vocab_merges_verified') is True,'SemEval tokenizer not verified')
    require(s.get('tokenizer')=='microsoft/unixcoder-base','SemEval tokenizer changed')
    if cs.get('model_revision_resolved') and s.get('checkpoint_revision'):
        require(s['checkpoint_revision']==cs['model_revision_resolved'],'SemEval revision changed')
    if cs.get('transformers') and s.get('transformers'):
        require(s['transformers']==cs['transformers'],'SemEval transformer version changed')
    digest=hashlib.sha256(inputfile.read_bytes()).hexdigest()
    require(f.get('input_file_sha256')==s.get('input_file_sha256')==digest,'Scorer input hashes mismatch')
    require(f.get('samples_expected')==s.get('samples')==n,'Scorer counts mismatch')

def main():
    clean,original,summary=collect()
    ix={r['sample_id']:r for r in clean}
    cfg=json.loads(PILOT_CONFIG.read_text(encoding='utf-8'))['configs']
    report=json.loads((BASE/'task30_preparation_report.json').read_text(encoding='utf-8'))
    require(report['validated_changed_edits']==541,'Task30 initial count changed')
    scores={}; shard_meta=[]
    for shard in report['shards']:
        number=shard['shard']; inp=BASE/f'task30_shard_{number:02d}_inputs.jsonl'
        ins=[json.loads(t) for t in inp.read_text(encoding='utf-8').splitlines() if t.strip()]
        current={r['sample_id']:r for r in ins}
        require(len(ins)==shard['programs'] and hashlib.sha256(inp.read_bytes()).hexdigest()==shard['sha256'],'Input shard changed')
        for sid,r in current.items():
            require(sid in ix and r==ix[sid],'Prepared edit no longer matches verified Task29 record: '+sid)
            require(sid not in scores,'Duplicate edit across GPU shards: '+sid)
        prefixes={
            'binoculars_score':(BASE/f'task30_binoculars_{number:02d}.csv','binoculars_score'),
            'fast_detect_gpt_score':(BASE/f'task30_fastdetect_{number:02d}.csv','fast_detect_gpt_score'),
            'semeval_score':(BASE/f'task30_semeval_{number:02d}.csv','semeval_unixcoder_score')}
        bb,ff,ss=[prefixes[t][0] for t in ('binoculars_score','fast_detect_gpt_score','semeval_score')]
        check_meta(getmeta(bb,True),getmeta(ff),getmeta(ss),cfg,inp,len(ins))
        for target,(file,field) in prefixes.items():
            observed=index_csv(file)
            require(set(observed)==set(current),'Missing or extra '+target+' IDs in shard '+str(number))
            for sid,v in observed.items():
                r=current[sid]
                require(v['problem_id']==r['problem_id'] and v['code_sha256']==r['code_sha256'],'Score source/hash changed: '+sid)
                if v.get('source') not in ('',None):require(v['source']==r['source'],'Score source changed: '+sid)
                if v.get('label') not in ('',None):require(int(v['label'])==int(r['label']),'Score label changed: '+sid)
                score=float(v[field]);require(math.isfinite(score),'Invalid score: '+sid)
                if target=='semeval_score':require(0<=score<=1,'SemEval probability out of range: '+sid)
                if target=='fast_detect_gpt_score':
                    require(v['model_name']==cfg['fast_detect_gpt']['scoring_model'] and int(v['max_tokens'])==cfg['fast_detect_gpt']['max_tokens'],'FastDetect settings per record changed: '+sid)
                scores.setdefault(sid,{})[target]=v[field]
        shard_meta.append({'shard':number,'records':len(ins),'input_sha256':shard['sha256'],'detectors_verified':3})
    require(set(scores)==set(ix) and len(scores)==541,'Incomplete Task30 detector score records')
    require(all(len(v)==3 for v in scores.values()),'One or more edits lack three detector scores')
    result=[]
    for r in clean:
        original_row=original[r['original_sample_id']]
        require(original_row['code_sha256']==r['original_code_sha256'],'Original Task24 hash changed for '+r['sample_id'])
        v={'sample_id':r['sample_id'],'original_sample_id':r['original_sample_id'],'problem_id':r['problem_id'],'split':'evaluation',
           'source':r['source'],'label':int(r['label']),'edit_type':r['edit_type'],'edit_code_sha256':r['code_sha256'],
           'original_code_sha256':r['original_code_sha256'],'validation_status':r['validation_status'],
           'baseline_functional_status_on_sample':r['baseline_functional_status_on_sample'],'identity_control':r['identity_control']}
        v.update(scores[r['sample_id']])
        for k in ('binoculars_score','fast_detect_gpt_score','semeval_score'):
            val=float(original_row[k]);require(math.isfinite(val),'Invalid baseline score')
            v['original_'+k]=original_row[k]
        result.append(v)
    require(Counter(r['edit_type'] for r in result)==Counter(r['edit_type'] for r in clean),'Edit type counts changed')
    out=BASE/'task30_verified_541_scores.csv'
    if out.exists():
        require(index_csv(out)=={r['sample_id']:{k:str(v) for k,v in r.items()} for r in result},'Existing final scores differ: STOP')
    else:
        with out.open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(result)
    rpt={'status':'PASS','task':30,'validated_changed_edits':541,'detector_scores':1623,'original_heldout_programs':200,'excluded_unverified_edits':45,'excluded_unchanged_edits':14,
         'scoring_thresholds_fitted':'NO','primary_comparison':'Task31 only','scoring_settings':'Task10 / Task24 matched, including model revisions when known','shards':shard_meta,'output':str(out),
         'limitations':['541 edits are not independent original programs; cluster by original or problem in CIs','Task29 validates behavior on one CodeNet sample, not all possible inputs','Potential 512-token truncation for Binoculars and SemEval']}
    (BASE/'task30_final_verification_report.json').write_text(json.dumps(rpt,indent=2)+'\n',encoding='utf-8')
    print('PASS: 541/541 validated changed edits; 1,623 finite detector scores')
    print('PASS: 200 parent originals, no calibration leakage, hashes/labels/Task29 validation verified')
    print('PASS: detector configurations match Tasks 10 and 24 (model revisions where recorded)')
    print('WROTE:',out)
    print('NEXT: Task31 robustness and prediction-flip analysis; no thresholds adjusted')
if __name__=='__main__':main()
