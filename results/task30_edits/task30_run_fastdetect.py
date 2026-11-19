#!/usr/bin/env python3
"""Task30: score 1–100 validated edited programs with Fast-DetectGPT.

This is a minimal batch wrapper for the analytic conditional-probability-curvature
criterion in Bao et al.'s official Fast-DetectGPT implementation:
https://github.com/baoguangsheng/fast-detect-gpt/blob/main/scripts/fast_detect_gpt.py

Defaults use the official demo's single-model gpt-neo-2.7B setting, in which
sampling and scoring distributions are the same. Preserve original code bytes.
Do not combine with scores from another model/truncation setup unless matched.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import pathlib
import sys
from datetime import datetime, timezone

import torch
import transformers
from transformers import AutoModelForCausalLM, AutoTokenizer

COLUMNS = ['sample_id','problem_id','source','label','code_sha256','fast_detect_gpt_score','token_count','model_name','max_tokens']


def analytic_criterion(logits, labels):
    """Equivalent to official get_sampling_discrepancy_analytic(ref, score, labels).

    When the same model supplies both ref and score, ref and score logits coincide.
    Use float32 for the probability/log-probability arithmetic to avoid FP16
    numerical overflow/underflow; this does not change the underlying criterion.
    """
    logits = logits.float()
    labels = labels.unsqueeze(-1)
    log_probs = torch.log_softmax(logits, dim=-1)
    probs = torch.softmax(logits, dim=-1)
    observed = log_probs.gather(-1, labels).squeeze(-1)
    expected = (probs * log_probs).sum(dim=-1)
    variance = (probs * log_probs.square()).sum(dim=-1) - expected.square()
    denominator = variance.sum(dim=-1).clamp_min(1e-12).sqrt()
    return ((observed.sum(dim=-1) - expected.sum(dim=-1)) / denominator).mean().item()


def write_meta(path, args, model, n):
    meta = {
        'detector': 'Fast-DetectGPT analytic conditional probability curvature',
        'source_url': 'https://github.com/baoguangsheng/fast-detect-gpt',
        'sampling_model': args.model,
        'scoring_model': args.model,
        'model_commit': getattr(model.config, '_commit_hash', None),
        'score_direction': 'higher = more machine-like',
        'model_dtype': 'float16',
        'criterion_numeric_dtype': 'float32',
        'max_tokens': args.max_tokens,
        'input_file': str(pathlib.Path(args.input).resolve()),
        'input_file_sha256': hashlib.sha256(pathlib.Path(args.input).read_bytes()).hexdigest(),
        'samples_expected': n,
        'torch': torch.__version__,
        'transformers': transformers.__version__,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'warning': 'Task30 edited nonpilot samples. Verify against Task10 config/truncation.',
    }
    pathlib.Path(str(path) + '.metadata.json').write_text(json.dumps(meta, indent=2) + '\n')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--model', default='EleutherAI/gpt-neo-2.7B')
    p.add_argument('--max-tokens', type=int, default=1024)
    p.add_argument('--cache-dir', default=None)
    args = p.parse_args()
    if not torch.cuda.is_available():
        sys.exit('ERROR: CUDA GPU is required. Use allocated Explorer GPU node.')
    inputs = [json.loads(s) for s in pathlib.Path(args.input).read_text().splitlines() if s.strip()]
    if not 1 <= len(inputs) <= 100 or len({r['sample_id'] for r in inputs}) != len(inputs):
        sys.exit(f'ERROR: expected 1–100 unique validated style-edited records, got {len(inputs)}')
    if not all(int(r['label']) in (0,1) and r['split']=='evaluation' and r['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT' for r in inputs):
        sys.exit('ERROR: invalid input labels, split or Task29 validation')
    for row in inputs:
        digest = hashlib.sha256(row['code'].encode('utf-8')).hexdigest()
        if digest != row['code_sha256']:
            sys.exit('ERROR: original code hash mismatch for ' + row['sample_id'])
    print('Loading sampling/scoring model:', args.model, flush=True)
    tok = AutoTokenizer.from_pretrained(args.model, cache_dir=args.cache_dir)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, torch_dtype=torch.float16, low_cpu_mem_usage=True,
        cache_dir=args.cache_dir,
    ).to('cuda').eval()
    out = pathlib.Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Recover if a job is interrupted; existing rows are validated against hashes.
    saved = {}
    if out.exists():
        with out.open(newline='') as f:
            for row in csv.DictReader(f):
                if row['sample_id'] in saved:
                    sys.exit('ERROR: duplicate existing output ' + row['sample_id'])
                saved[row['sample_id']] = row
        inp = {r['sample_id']: r for r in inputs}
        for sample_id, old in saved.items():
            if sample_id not in inp or old['code_sha256'] != inp[sample_id]['code_sha256'] or old['model_name'] != args.model or int(old['max_tokens']) != args.max_tokens:
                sys.exit('ERROR: resume CSV incompatible with inputs/settings: ' + sample_id)
    else:
        with out.open('w', newline='') as f:
            csv.DictWriter(f, fieldnames=COLUMNS).writeheader()
    write_meta(out, args, model, len(inputs))
    for idx, r in enumerate(inputs, 1):
        if r['sample_id'] in saved:
            print(f'[SKIP {idx:02d}/{len(inputs)}] {r["sample_id"]} already scored', flush=True)
            continue
        batch = tok(r['code'], return_tensors='pt', truncation=True, max_length=args.max_tokens)
        ids = batch['input_ids'].to('cuda')
        if ids.size(1) < 2:
            sys.exit('ERROR: text too short to score: ' + r['sample_id'])
        try:
            with torch.inference_mode():
                logits = model(input_ids=ids).logits[:, :-1, :]
                score = analytic_criterion(logits, ids[:, 1:])
            if not math.isfinite(score):
                sys.exit('ERROR: non-finite score: ' + r['sample_id'])
            result = {
                'sample_id': r['sample_id'], 'problem_id': r['problem_id'],
                'source': r['source'], 'label': r['label'],
                'code_sha256': r['code_sha256'],
                'fast_detect_gpt_score': format(score, '.10g'),
                'token_count': ids.size(1) - 1,
                'model_name': args.model, 'max_tokens': args.max_tokens,
            }
            with out.open('a', newline='') as f:
                w = csv.DictWriter(f, fieldnames=COLUMNS)
                w.writerow(result)
                f.flush(); os.fsync(f.fileno())
            print(f'[SCORE {idx:02d}/{len(inputs)}] {r["sample_id"]} Fast-DetectGPT={score:.8f}', flush=True)
            del logits, batch, ids
        except RuntimeError as exc:
            print(f'ERROR on {r["sample_id"]}: {exc}', file=sys.stderr, flush=True)
            raise
    print(f'DONE: wrote {len(inputs)} Fast-DetectGPT scores to', out, flush=True)

if __name__ == '__main__':
    main()
