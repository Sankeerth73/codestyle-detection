#!/usr/bin/env python3
"""Task33: score a validated edit shard using original Binoculars settings on one CUDA GPU.

Uses the official Binoculars Falcon observer/performer pair and max 512 tokens.
Loads the models one at a time in FP16 on a single V100, caches observer
logits in host RAM, and computes the paper's perplexity/cross-entropy ratio.
A float32 reduction is used for numerical stability, so results may differ
slightly from the upstream BF16 implementation; don't mix score sets without
first checking comparability.
"""
import argparse
import csv
import gc
import hashlib
import json
import math
import os
import platform
import time
from pathlib import Path

import torch
import torch.nn.functional as F
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer

OBS_ID = 'tiiuae/falcon-7b'
PERF_ID = 'tiiuae/falcon-7b-instruct'
FIELDS = ['sample_id', 'problem_id', 'code_sha256', 'binoculars_score', 'fast_detect_gpt_score', 'semeval_score']


def load_inputs(path):
    out = []
    for raw in path.read_text(encoding='utf-8').splitlines():
        if raw.strip():
            obj = json.loads(raw)
            digest = hashlib.sha256(obj['code'].encode('utf-8')).hexdigest()
            if digest != obj['code_sha256']:
                raise ValueError(f"Hash mismatch for {obj['sample_id']}")
            out.append(obj)
    if not 1 <= len(out) <= 100 or len(set(x['sample_id'] for x in out)) != len(out):
        raise ValueError(f'Expected 1–100 unique normalized original programs; found {len(out)}')
    if not all(int(x['label']) in (0, 1) and x['split']=='evaluation' and x['validation_status']=='TASK33_BEHAVIOR_CHECKED' for x in out):
        raise ValueError('Only validated held-out edits can be scored')
    return out


def get_model(name):
    print(f'Loading {name} on CUDA in FP16...', flush=True)
    model = AutoModelForCausalLM.from_pretrained(
        name,
        torch_dtype=torch.float16,
        device_map={'': 'cuda:0'},
        trust_remote_code=True,
        low_cpu_mem_usage=True,
    )
    model.eval()
    return model


def encode(tokenizer, code):
    v = tokenizer(code, return_tensors='pt', truncation=True, max_length=512,
                  return_token_type_ids=False)
    if v['input_ids'].shape[1] < 2:
        raise ValueError('Input tokenizes to fewer than 2 tokens')
    return {k: val.to('cuda:0') for k, val in v.items()}


def score_pair(observer_logits_cpu, performer_logits, ids):
    """Binoculars score: performer conditional CE / observer-to-performer CE."""
    p_logits = observer_logits_cpu.to(device='cuda:0', dtype=torch.float32)
    q_logits = performer_logits.float()
    # Official perplexity(): next-token negative log likelihood excludes final logit.
    next_token_ce = F.cross_entropy(q_logits[:-1], ids[1:], reduction='mean')
    # Official entropy(): observer's distribution at EVERY input token position
    # compared to performer's logits. No padding exists for batch size one.
    observer_probs = F.softmax(p_logits, dim=-1)
    cross_entropy = -(observer_probs * F.log_softmax(q_logits, dim=-1)).sum(dim=-1).mean()
    result = (next_token_ce / cross_entropy).item()
    if not math.isfinite(result):
        raise ValueError('Non-finite detector score')
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('inputs', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    inputs = load_inputs(args.inputs)
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA GPU unavailable. Run inside your GPU allocation.')
    args.output.parent.mkdir(parents=True, exist_ok=True)

    print(f'Task33: scoring {len(inputs)} normalized originals', flush=True)
    print('GPU:', torch.cuda.get_device_name(0), flush=True)
    print('Model pair:', OBS_ID, '+', PERF_ID, flush=True)
    print('Loading tokenizer...', flush=True)
    tokenizer = AutoTokenizer.from_pretrained(OBS_ID, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    observer_logits = []
    tokens_seen = []

    observer = get_model(OBS_ID)
    with torch.inference_mode():
        for i, record in enumerate(inputs, 1):
            features = encode(tokenizer, record['code'])
            logits = observer(**features, use_cache=False).logits[0]
            observer_logits.append(logits.detach().to(device='cpu', dtype=torch.float16))
            tokens_seen.append(features['input_ids'][0].detach().cpu())
            print(f'[OBS {i:02d}/{len(inputs)}] {record["sample_id"]} tokens={logits.shape[1-1]}x{logits.shape[-1]}', flush=True)
            del logits, features
    del observer
    gc.collect()
    torch.cuda.empty_cache()
    print('Observer finished; GPU memory cleared. Loading performer...', flush=True)

    performer = get_model(PERF_ID)
    with open(args.output, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        f.flush()
        with torch.inference_mode():
            for i, (record, p_logits, token_ids) in enumerate(zip(inputs, observer_logits, tokens_seen), 1):
                features = encode(tokenizer, record['code'])
                assert torch.equal(features['input_ids'][0].cpu(), token_ids), 'Tokenizer mismatch'
                logits = performer(**features, use_cache=False).logits[0]
                score = score_pair(p_logits, logits, features['input_ids'][0])
                writer.writerow({
                    'sample_id': record['sample_id'],
                    'problem_id': record['problem_id'],
                    'code_sha256': record['code_sha256'],
                    'binoculars_score': repr(score),
                    'fast_detect_gpt_score': '',
                    'semeval_score': '',
                })
                f.flush()
                print(f'[SCORE {i:02d}/{len(inputs)}] {record["sample_id"]} Binoculars={score:.8f}', flush=True)
                del logits, features
    metadata = {
        'purpose': 'Task 33: 1–100 validated style edits per shard',
        'inputs': str(args.inputs), 'output': str(args.output),
        'observer_model': OBS_ID, 'performer_model': PERF_ID,
        'model_dtype': 'float16', 'reductions_dtype': 'float32',
        'max_token_observed': 512, 'gpu': torch.cuda.get_device_name(0),
        'pytorch': torch.__version__, 'transformers': transformers.__version__,
        'note': 'Task33 normalized originals, behavior checked; preserve Task24 detector configuration.',
    }
    args.output.with_suffix('.metadata.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    print(f'DONE: wrote {len(inputs)} Binoculars scores to', args.output, flush=True)


if __name__ == '__main__':
    main()
