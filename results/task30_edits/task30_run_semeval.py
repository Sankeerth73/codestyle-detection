#!/usr/bin/env python3
"""Task30: same SemEval UniXcoder model, verified tokenizer and max_length=512 as pilot.
Runs on one unchanged validated style-edited shard, resumes safely if interrupted.
"""
import argparse, csv, hashlib, json, math, os
from pathlib import Path
from datetime import datetime, timezone

MODEL='letheviet/sem-eval-2026-task-13-subtask-a-unixcoder-code-detector'
TOKENIZER_BASE='microsoft/unixcoder-base'
FIELDS=['sample_id','problem_id','source','label','code_sha256','semeval_unixcoder_score']

def write_csv(path, rows):
    temp=path.with_suffix('.tmp')
    with temp.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader();w.writerows(rows)
    os.replace(temp,path)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',required=True,type=Path)
    ap.add_argument('--output',required=True,type=Path)
    args=ap.parse_args()
    records=[json.loads(s) for s in args.input.read_text(encoding='utf-8').splitlines() if s.strip()]
    assert 1 <= len(records) <= 100 and len({r['sample_id'] for r in records})==len(records),'Expected 1–100 unique validated edits'
    assert all(int(r['label']) in (0,1) and r['split']=='evaluation' and r['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT' for r in records)
    for r in records:
        assert hashlib.sha256(r['code'].encode('utf-8')).hexdigest()==r['code_sha256'],r['sample_id']
    import torch, transformers
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    from huggingface_hub import hf_hub_download
    if not torch.cuda.is_available(): raise RuntimeError('GPU unavailable; use courses-gpu')
    print('Checking checkpoint tokenizer against base tokenizer...',flush=True)
    base=AutoTokenizer.from_pretrained(TOKENIZER_BASE,use_fast=False)
    tok_file=hf_hub_download(MODEL,'tokenizer.json')
    custom=json.loads(Path(tok_file).read_text(encoding='utf-8'))
    vocab_matches=custom['model']['vocab']==base.encoder
    pairs=[tuple(m.split()) if isinstance(m,str) else tuple(m) for m in custom['model']['merges']]
    merges_match=len(pairs)==len(base.bpe_ranks) and all(base.bpe_ranks.get(p)==i for i,p in enumerate(pairs))
    if not vocab_matches or not merges_match:raise ValueError('STOP: SemEval tokenizer mismatches UniXcoder base')
    print('Tokenizer vocab and merges MATCH',flush=True)
    model=AutoModelForSequenceClassification.from_pretrained(MODEL).to('cuda').eval()
    if model.config.num_labels!=2:raise ValueError('Unexpected number of classifier labels')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    previous={}
    if args.output.exists():
        with args.output.open(encoding='utf-8',newline='') as f:
            for row in csv.DictReader(f):
                sid=row['sample_id']
                if sid in previous:raise ValueError('Duplicate saved SemEval record: '+sid)
                previous[sid]=row
        indexed={r['sample_id']:r for r in records}
        for sid,row in previous.items():
            if sid not in indexed or row['code_sha256']!=indexed[sid]['code_sha256']:
                raise ValueError('Cannot resume SemEval: ID/hash mismatch: '+sid)
    for i,r in enumerate(records,1):
        sid=r['sample_id']
        if sid in previous:
            print(f'[SKIP {i}/{len(records)}] {sid}',flush=True);continue
        features=base(r['code'],return_tensors='pt',truncation=True,max_length=512)
        features={k:v.to('cuda') for k,v in features.items()}
        with torch.inference_mode():
            logits=model(**features).logits.float().flatten()
            score=float(torch.softmax(logits,dim=-1)[1].item())
        if not math.isfinite(score) or not 0<=score<=1: raise ValueError('Invalid score '+sid)
        previous[sid]={key:r[key] for key in ['sample_id','problem_id','source','label','code_sha256']}
        previous[sid]['semeval_unixcoder_score']=format(score,'.10g')
        write_csv(args.output,[previous[v['sample_id']] for v in records if v['sample_id'] in previous])
        print(f'[SCORE {i}/{len(records)}] {sid} P(machine)={score:.8f}',flush=True)
    metadata={'detector':'SemEval-2026 Task13 Subtask A UniXcoder','checkpoint':MODEL,'checkpoint_revision':getattr(model.config,'_commit_hash',None),'tokenizer':TOKENIZER_BASE,'tokenizer_vocab_merges_verified':True,'max_length':512,'machine_label_index':1,'score_direction':'higher = more machine-like','transformers':transformers.__version__,'torch':torch.__version__,'created_utc':datetime.now(timezone.utc).isoformat(),'samples':len(records),'input_file_sha256':hashlib.sha256(args.input.read_bytes()).hexdigest()}
    Path(str(args.output)+'.metadata.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    print(f'DONE: wrote {len(records)} SemEval scores to',args.output,flush=True)

if __name__=='__main__':main()
