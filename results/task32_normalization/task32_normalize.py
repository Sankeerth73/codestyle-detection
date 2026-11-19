#!/usr/bin/env python3
"""Task 32: deterministic AST-based style normalization; no detector scoring.

Normalizes original held-out programs and Task29-approved style edits independently.
Does not use the labels, detector scores, or the editing maps to choose output.
Functional tests and detector evaluation are reserved for Task 33.
"""
from __future__ import annotations
import ast, argparse, builtins, csv, hashlib, json, keyword, os, tempfile
from pathlib import Path
from collections import Counter, defaultdict

ROOT=Path('results')
ORIG=ROOT/'task28_edits/task28_evaluation_originals_200.jsonl'
EDITS=ROOT/'task29_validation/results/task29_validated_changed_edits.jsonl'
FINAL30=ROOT/'task30_edits/task30_verified_541_scores.csv'
OUT=ROOT/'task32_normalization'
PREFIX='__csnorm_v_'
DYNAMIC={'eval','exec','globals','locals','vars','dir','getattr','setattr','delattr','__dict__','__builtins__','__all__','_getframe','currentframe','getsource','__code__','co_varnames','f_locals','f_globals'}

def require(x,msg):
    if not x: raise ValueError('STOP: '+msg)

def sha(s): return hashlib.sha256(s.encode('utf-8')).hexdigest()
def read_jsonl(p):
    require(p.is_file(),f'Missing source file: {p}')
    return [json.loads(line) for line in p.read_text(encoding='utf-8-sig').splitlines() if line.strip()]

def write_fixed(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        require(path.read_bytes()==data,f'Existing output differs; refusing overwrite: {path}')
        return
    fd,tmp=tempfile.mkstemp(prefix='.task32_',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def emit_jsonl(path,records):
    write_fixed(path, ''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in records).encode('utf-8'))

def structural(tree): return ast.dump(tree, include_attributes=False)

def normalize(code):
    """AST canonicalization, independent of edit class and author label.

    Matching structural code collapses whitespace, ordinary comments, and safely
    eligible identifier spellings. Conservative exclusions mirror pilot policy.
    """
    parsed=ast.parse(code)
    nodes=list(ast.walk(parsed))
    assigned={n.id for n in nodes if isinstance(n,ast.Name) and isinstance(n.ctx,(ast.Store,ast.Del))}
    excluded=set(dir(builtins))|set(keyword.kwlist)|DYNAMIC
    reasons=[]
    if any(isinstance(n,ast.Name) and n.id.startswith(PREFIX) for n in nodes):
        reasons.append('existing_normalizer_prefix')
    if any(isinstance(n,ast.alias) and n.name=='*' for n in nodes):
        reasons.append('star_import')
    if any(isinstance(n,ast.Name) and n.id in DYNAMIC for n in nodes) or any(isinstance(n,ast.Attribute) and n.attr in DYNAMIC for n in nodes):
        reasons.append('dynamic_or_reflective_access')
    if hasattr(ast,'TypeAlias') and any(isinstance(n,ast.TypeAlias) for n in nodes):
        reasons.append('type_alias')
    for n in nodes:
        if isinstance(n,ast.arg): excluded.add(n.arg)
        elif isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            excluded.add(n.name)
            if isinstance(n,ast.ClassDef):
                excluded.update(k.id for k in ast.walk(n) if isinstance(k,ast.Name))
        elif isinstance(n,ast.alias): excluded.add(n.asname or n.name.split('.')[0])
        elif isinstance(n,(ast.Global,ast.Nonlocal)): excluded.update(n.names)
        elif isinstance(n,ast.ExceptHandler) and n.name: excluded.add(n.name)
        elif isinstance(n,(ast.MatchAs,ast.MatchStar)) and n.name: excluded.add(n.name)
        elif isinstance(n,ast.MatchMapping) and n.rest: excluded.add(n.rest)
        elif isinstance(n,ast.JoinedStr): excluded.update(k.id for k in ast.walk(n) if isinstance(k,ast.Name))
    eligible=assigned-excluded
    eligible={name for name in eligible if not name.startswith('_') and not name.isupper() and name.isascii()}
    # First occurrence order is unaffected by the pilot's consistent renaming.
    order=[]
    for n in nodes:
        if isinstance(n,ast.Name) and isinstance(n.ctx,(ast.Store,ast.Del)) and n.id in eligible and n.id not in order:
            order.append(n.id)
    # If dynamic access, all names remain untouched, while layout/comments normalize.
    mapping={} if reasons else {name:f'{PREFIX}{i:04d}' for i,name in enumerate(order)}
    if any(new in {n.id for n in nodes if isinstance(n,ast.Name)} for new in mapping.values()):
        reasons.append('normalizer_name_collision'); mapping={}
    clone=ast.parse(code)
    class Rewriter(ast.NodeTransformer):
        def visit_Name(self,n):
            if n.id in mapping: n.id=mapping[n.id]
            return n
    clone=Rewriter().visit(clone)
    ast.fix_missing_locations(clone)
    normalized=ast.unparse(clone).rstrip('\n')+'\n'
    reparsed=ast.parse(normalized)
    require(structural(reparsed)==structural(clone),'AST changed after normalization / unparse')
    if mapping:
        invert={value:key for key,value in mapping.items()}
        class Undo(ast.NodeTransformer):
            def visit_Name(self,n):
                if n.id in invert:n.id=invert[n.id]
                return n
        undo=Undo().visit(reparsed)
        require(structural(undo)==structural(parsed),'Name changes affected AST beyond identifiers')
    else:
        require(structural(reparsed)==structural(parsed),'AST structural discrepancy without rename')
    return normalized,dict(renamed_identifier_count=len(mapping),renaming_policy='skipped' if reasons else 'eligible_assigned_identifiers',reasons=reasons)

def load_data():
    orig=read_jsonl(ORIG); edits=read_jsonl(EDITS)
    require(len(orig)==200 and len(edits)==541,'Expected 200 originals and 541 validated edits')
    origin={r['sample_id']:r for r in orig}
    require(len(origin)==200,'Duplicate original ID')
    require(len({r['problem_id'] for r in orig})==100,'Expected 100 evaluation problems')
    require(all(r['split']=='evaluation' and sha(r['code'])==r['code_sha256'] for r in orig),'Original hash/split mismatch')
    require(sum(r['label']==0 for r in orig)==100 and sum(r['label']==1 for r in orig)==100,'Original class balance mismatch')
    seen=set()
    for r in edits:
        sid,oid=r['sample_id'],r['original_sample_id']
        require(sid not in seen and oid in origin, f'Unknown or duplicate edit {sid}')
        seen.add(sid)
        p=origin[oid]
        require(r['split']=='evaluation' and r['edit_type'] in ('format','naming','comments'),f'Invalid edit type/split {sid}')
        require(sid==oid+'_'+r['edit_type'] and r['original_code_sha256']==p['code_sha256'],f'Parent mismatch {sid}')
        require(r['code_sha256']==sha(r['code']) and r['code_sha256']!=p['code_sha256'],f'Edited code hash mismatch {sid}')
        require(r['validation_status']=='VALIDATED_SAME_SAMPLE_OUTPUT' and r['identity_control']=='STABLE_SUCCESS',f'Unvalidated edit {sid}')
        require(r['baseline_stdout_sha256']==r['edited_stdout_sha256'],f'Output mismatch {sid}')
        require(r['problem_id']==p['problem_id'] and int(r['label_numeric'])==p['label'],f'Label mismatch {sid}')
    require(FINAL30.is_file(),'Missing Task30 final verified score file')
    with FINAL30.open(newline='',encoding='utf-8-sig') as f: scored=list(csv.DictReader(f))
    require(len(scored)==541 and {r['sample_id'] for r in scored}==seen,'Task30 verified results do not match edits')
    edits_by_id={r['sample_id']:r for r in edits}
    for r in scored:
        require(r['edit_code_sha256']==edits_by_id[r['sample_id']]['code_sha256'],f'Task30 hash mismatch {r["sample_id"]}')
    return orig,edits

def process(orig,edits):
    orig_out=[]; edits_out=[]; orig_by_id={}
    for r in orig:
        norm,detail=normalize(r['code'])
        record=dict(sample_id=r['sample_id'],problem_id=r['problem_id'],source=r['source'],label=r['label'],split='evaluation', original_code_sha256=r['code_sha256'], normalized_code=norm,normalized_code_sha256=sha(norm), normalization_detail=detail)
        orig_out.append(record);orig_by_id[r['sample_id']]=record
    for r in edits:
        norm,detail=normalize(r['code'])
        parent=orig_by_id[r['original_sample_id']]
        edits_out.append(dict(sample_id=r['sample_id'], original_sample_id=r['original_sample_id'],problem_id=r['problem_id'],source=r['source'],label=int(r['label_numeric']),split='evaluation',edit_type=r['edit_type'],original_code_sha256=r['original_code_sha256'],edited_code_sha256=r['code_sha256'],normalized_code=norm,normalized_code_sha256=sha(norm),normalized_parent_sha256=parent['normalized_code_sha256'],normalized_matches_parent=sha(norm)==parent['normalized_code_sha256'],normalization_detail=detail))
    return orig_out,edits_out

def run(preflight=False):
    orig,edits=load_data()
    print('PASS: 200 held-out originals, 541 Task29-validated edits, and matching Task30 hashes')
    print('PASS: source/label/problem matching; calibration excluded; no detector scores used for normalization')
    if preflight:
        print('PREFLIGHT ONLY: no normalized files written')
        return
    originals,edited=process(orig,edits)
    require(len(originals)==200 and len(edited)==541,'Incorrect normalized record count')
    counts=Counter(r['edit_type'] for r in edited)
    matches=Counter(r['edit_type'] for r in edited if r['normalized_matches_parent'])
    require(sum(counts.values())==541,'Edit count mismatch')
    unique={r['normalized_code_sha256'] for r in originals+edited}
    print('PASS: normalized ASTs reparse and verify against originals; independent deterministic normalization')
    print('Normalizations equal to normalized parent (NOT a detector-performance result):')
    for k in ('format','naming','comments'):
        print(f'  {k:9s} {matches[k]}/{counts[k]}')
    print(f'UNIQUE NORMALIZED PROGRAMS: {len(unique)} across 741 inputs')
    summary=dict(task=32,scope='held-out evaluation only',normalization='AST unparse for formatting/comments; conservative deterministic alpha-renaming of eligible assigned identifiers',originals=200,validated_edits=541,total_normalized=741,unique_normalized_hashes=len(unique),counts_by_edit_type=dict(counts),parent_canonical_matches_by_edit_type=dict(matches),source='Task28 originals and Task29 validated edits',functional_execution='NOT RUN (Task33)',detector_scoring='NOT RUN (Task33)',limitation='Sample functional equivalence must be checked in Task33. AST equivalence and matching code hashes alone do not prove runtime equivalence on all inputs.')
    OUT.mkdir(parents=True,exist_ok=True)
    emit_jsonl(OUT/'task32_normalized_originals_200.jsonl',originals)
    emit_jsonl(OUT/'task32_normalized_validated_edits_541.jsonl',edited)
    write_fixed(OUT/'task32_summary.json',(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode())
    print('WROTE:',OUT/'task32_normalized_originals_200.jsonl')
    print('WROTE:',OUT/'task32_normalized_validated_edits_541.jsonl')
    print('WROTE:',OUT/'task32_summary.json')
    print('NEXT: Task33 checks sample behavior, scores normalized code, and evaluates impact; do not change Task25 thresholds')

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--preflight',action='store_true'); args=a.parse_args()
    run(args.preflight)
