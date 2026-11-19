#!/usr/bin/env python3
"""Task 24: strictly verify and merge 48 original pilot + 252 original nonpilot scores.
Standard library. No thresholds, calibration, AUROC, or use of held-out labels for model selection.
Original code remains untouched. This script refuses mismatched code hashes/configs.
"""
import csv, hashlib, json, math
from collections import Counter
from pathlib import Path

DIR = Path('results/task24_main')
BASE = Path('results/task9_gpt_pilot/task10_pilot_48_FINAL.csv')
BASE_META = Path('results/task9_gpt_pilot/task10_final_verification_report.json')
FIELDS=['sample_id','problem_id','split','original_partition','pilot','source','assigned_model','label','code_sha256','python_syntax','functional_sample_status','provenance_flag','binoculars_score','fast_detect_gpt_score','semeval_score']

def require(ok, reason):
    if not ok:raise ValueError('STOP: '+reason)

def read_csv(path):
    require(path.is_file(),'missing '+str(path))
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def read_json(path):
    require(path.is_file(),'missing '+str(path))
    return json.loads(path.read_text(encoding='utf-8'))

def index(rows, name):
    out={}
    for r in rows:
        sid=r['sample_id']
        require(sid and sid not in out, name+' duplicate/blank sample: '+repr(sid))
        out[sid]=r
    return out

def comparable(a,b,key,context):
    require(a.get(key)==b.get(key),f'{context} incompatible {key}: {a.get(key)!r} vs {b.get(key)!r}')

def check_configs(b, f, s, cfg, i):
    for key in ('observer_model','performer_model','model_dtype','reductions_dtype','max_token_observed','pytorch','transformers'):
        comparable(b,cfg['binoculars'],key,'Binoculars shard '+i)
    for key in ('sampling_model','scoring_model','model_dtype','criterion_numeric_dtype','max_tokens','torch','transformers'):
        comparable(f,cfg['fast_detect_gpt'],key,'Fast-DetectGPT shard '+i)
    if cfg['fast_detect_gpt'].get('model_commit') and f.get('model_commit'):
        comparable(f,cfg['fast_detect_gpt'],'model_commit','Fast-DetectGPT shard '+i)
    require(s.get('checkpoint')==cfg['semeval'].get('model'),'SemEval model changed since pilot')
    require(s.get('max_length')==cfg['semeval'].get('max_length_tokens')==512,'SemEval max tokens changed')
    require(s.get('machine_label_index')==cfg['semeval'].get('machine_label_index')==1,'SemEval label mapping changed')
    require(s.get('tokenizer_vocab_merges_verified') is True,'SemEval tokenizer verification not confirmed')
    if cfg['semeval'].get('model_revision_resolved') and s.get('checkpoint_revision'):
        require(s['checkpoint_revision']==cfg['semeval']['model_revision_resolved'],'SemEval model revision changed')
    if cfg['semeval'].get('transformers') and s.get('transformers'):
        require(s['transformers']==cfg['semeval']['transformers'],'SemEval transformers version changed')

def build():
    canon=[json.loads(t) for t in (DIR/'canonical_300_scoring_inputs.jsonl').read_text(encoding='utf-8').splitlines() if t.strip()]
    require(len(canon)==300,'frozen input not 300')
    by_id=index(canon,'frozen canonical')
    require(all(hashlib.sha256(r['code'].encode('utf-8')).hexdigest()==r['code_sha256'] for r in canon),'frozen code hash changed')
    pilot=index(read_csv(BASE),'Task10 baseline')
    require(len(pilot)==48 and {r['sample_id'] for r in canon if r['pilot']}==set(pilot),'48 pilot originals missing/mismatched')
    cfg=read_json(BASE_META)['configs']
    found={}
    metadata=[]
    expected_nonpilot={r['sample_id'] for r in canon if not r['pilot']}
    for shard in ('01','02'):
        inp=DIR/f'task24_shard_{shard}_inputs.jsonl'
        require(inp.is_file(),'missing prepared input: '+str(inp))
        ins=[json.loads(t) for t in inp.read_text(encoding='utf-8').splitlines() if t.strip()]
        inp_ix=index(ins,'input shard '+shard)
        require(len(ins)==126,'not 126 inputs in shard '+shard)
        for sid,raw in inp_ix.items():
            require(sid in by_id and not raw['pilot'],'nonpilot original missing: '+sid)
            require(raw['code_sha256']==by_id[sid]['code_sha256'] and raw['code']==by_id[sid]['code'],'prepared input mismatch: '+sid)
            require(sid not in found,'duplicate nonpilot across shards: '+sid)
        score_files={
            'binoculars_score':(DIR/f'task24_binoculars_{shard}.csv','binoculars_score'),
            'fast_detect_gpt_score':(DIR/f'task24_fastdetect_{shard}.csv','fast_detect_gpt_score'),
            'semeval_score':(DIR/f'task24_semeval_{shard}.csv','semeval_unixcoder_score'),
        }
        bfile,ffile,sfile=[score_files[k][0] for k in score_files]
        bmeta=read_json(bfile.with_suffix('.metadata.json'))
        fmeta=read_json(Path(str(ffile)+'.metadata.json'))
        smeta=read_json(Path(str(sfile)+'.metadata.json'))
        check_configs(bmeta,fmeta,smeta,cfg,shard)
        require(fmeta.get('input_file_sha256')==hashlib.sha256(inp.read_bytes()).hexdigest(),'FastDetect input changed')
        require(smeta.get('input_file_sha256')==hashlib.sha256(inp.read_bytes()).hexdigest(),'SemEval input changed')
        require(fmeta.get('samples_expected')==126 and smeta.get('samples')==126,'metadata output counts invalid')
        shard_scores={}
        for field,(file,source_field) in score_files.items():
            observed=index(read_csv(file),str(file))
            require(set(observed)==set(inp_ix),'missing/extra IDs in '+str(file))
            for sid,row in observed.items():
                original=inp_ix[sid]
                require(row['problem_id']==original['problem_id'] and row['code_sha256']==original['code_sha256'], f'code hash/id mismatch for {sid} in {file}')
                if row.get('label') not in (None,''):
                    require(int(row['label'])==int(original['label']),'label mismatch in '+str(file))
                if row.get('source') not in (None,''):
                    require(row['source']==original['source'],'source mismatch in '+str(file))
                score=float(row[source_field]);require(math.isfinite(score),'invalid score for '+sid)
                if field=='semeval_score':require(0<=score<=1,'SemEval score out of range '+sid)
                if field=='fast_detect_gpt_score':
                    require(row.get('model_name')==cfg['fast_detect_gpt']['scoring_model'],'Fast model change '+sid)
                    require(int(row['max_tokens'])==cfg['fast_detect_gpt']['max_tokens'],'Fast max tokens change '+sid)
                shard_scores.setdefault(sid,{})[field]=row[source_field]
        require(len(shard_scores)==126,'incomplete scored shard '+shard)
        found.update(shard_scores)
        metadata.append({'shard':shard, 'input_sha256':hashlib.sha256(inp.read_bytes()).hexdigest(), 'count':len(shard_scores), 'models_verified_against_pilot':True})
    require(set(found)==expected_nonpilot,'252 nonpilot scoring record set mismatch')
    result=[]
    for r in sorted(canon,key=lambda x:(x['problem_id'],int(x['label']))):
        sid=r['sample_id']
        assign='GPT' if any(g['source']=='GPT-4o-mini' for g in canon if g['problem_id']==r['problem_id']) else 'Qwen'
        scores=pilot[sid] if r['pilot'] else found[sid]
        if r['pilot']:
            require(scores['code_sha256']==r['code_sha256'],'pilot code changed: '+sid)
        row={k:r.get(k,'') for k in ('sample_id','problem_id','split','original_partition','source','label','code_sha256','python_syntax','functional_sample_status','provenance_flag')}
        row['pilot']=str(bool(r['pilot']));row['assigned_model']=assign
        for k in ('binoculars_score','fast_detect_gpt_score','semeval_score'):
            v=float(scores[k]);require(math.isfinite(v),'non-finite merged score: '+sid)
            row[k]=scores[k]
        result.append(row)
    require(len(result)==300 and len({r['sample_id'] for r in result})==300,'merged score count mismatch')
    require(Counter(r['split'] for r in result)=={'calibration':100,'evaluation':200},'merged split counts invalid')
    require(Counter((r['assigned_model'],int(r['label'])) for r in result)=={('GPT',0):75,('GPT',1):75,('Qwen',0):75,('Qwen',1):75},'model/label counts invalid')
    out=DIR/'task24_verified_300_scores.csv'
    with out.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(result)
    report={'status':'PASS - original 300 programs scored and matched to frozen code hashes','programs':len(result),'pilot_reused':48,'nonpilot_newly_scored':252,'detector_scores':900,'calibration_programs':100,'evaluation_programs':200,'pilot_config_check':'PASS: same detector settings and revision check where recorded','shards':metadata,'output':str(out),'important':'Do not use held-out evaluation results to select thresholds. Threshold calibration is Task25; held-out performance analysis is Task26.'}
    (DIR/'task24_final_verification_report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('PASS: 300/300 original programs, 150 pairs, all hashes, labels, splits, three detector scores verified')
    print('PASS: 48 existing Task10 pilot programs + 252 newly scored nonpilot originals')
    print('PASS: detector configurations match Task10, including model revisions when known')
    print('WROTE:',out)
    print('NEXT: Task25 threshold calibration on calibration subset only')

if __name__=='__main__':build()
