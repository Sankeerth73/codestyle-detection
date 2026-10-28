"""Shared Task 4 input checks and deterministic style transformations. No code execution."""
import ast
import builtins
from collections import defaultdict
import hashlib
import io
import json
import keyword
from pathlib import Path
import re
import tokenize

EDIT_TYPES = ('format', 'naming', 'comments')
BLACK_VERSION = '26.10.1'
PASS = {'PASS', 'PASS_WHITESPACE_NORMALIZED'}
TEMPLATE = '# Process the input and produce the required output.\n'


class Task4Error(Exception):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_jsonl(path):
    result = []
    for number, line in enumerate(Path(path).read_text(encoding='utf-8-sig').splitlines(), 1):
        if line.strip():
            try:
                row = json.loads(line)
            except ValueError as exc:
                raise Task4Error(f'{path}:{number}: invalid JSON') from exc
            if not isinstance(row, dict):
                raise Task4Error(f'{path}:{number}: expected an object')
            result.append(row)
    return result


def load_originals(path, expected_pairs=11):
    result = {}
    pairs = defaultdict(list)
    for row in read_jsonl(path):
        sid, pid = row.get('sample_id'), row.get('problem_id')
        if not isinstance(sid, str) or sid in result:
            raise Task4Error('Missing or duplicate original sample_id: ' + str(sid))
        if not isinstance(pid, str) or not re.fullmatch(r'p\d{5}', pid):
            raise Task4Error('Invalid original problem ID: ' + str(pid))
        if row.get('pair_id') != pid or row.get('label') not in ('human', 'machine'):
            raise Task4Error('Invalid pair ID or label: ' + sid)
        if not isinstance(row.get('code'), str) or not row['code'].strip():
            raise Task4Error('Missing original code: ' + sid)
        if sha(row['code'].encode()) != row.get('code_sha256'):
            raise Task4Error('Original code hash mismatch: ' + sid)
        if row.get('validation_status') not in PASS:
            raise Task4Error('Original was not retained as passing in Task 3: ' + sid)
        for field in ('sample_input_sha256', 'sample_output_sha256'):
            if not isinstance(row.get(field), str) or not re.fullmatch('[a-f0-9]{64}', row[field]):
                raise Task4Error('Missing Task 3 sample hash: ' + sid)
        result[sid] = row
        pairs[pid].append(row)
    if len(pairs) != expected_pairs:
        raise Task4Error(f'Expected {expected_pairs} retained pairs; found {len(pairs)}.')
    for pid, rows in pairs.items():
        if len(rows) != 2 or {r['label'] for r in rows} != {'human', 'machine'}:
            raise Task4Error('Pair must have exactly one human and one machine solution: ' + pid)
        if len({(r['sample_input_sha256'], r['sample_output_sha256']) for r in rows}) != 1:
            raise Task4Error('Human/AI test hashes differ: ' + pid)
    return result


def tree(code):
    return ast.parse(code)


def structural_dump(code):
    return ast.dump(tree(code), include_attributes=False)


def tokens(code):
    return list(tokenize.generate_tokens(io.StringIO(code).readline))


def apply_spans(code, spans):
    # Offsets are UTF-8 byte offsets, as used by the AST. Work backwards to
    # preserve all other characters, whitespace, strings, and comments exactly.
    data = code.encode('utf-8')
    previous = len(data) + 1
    for start, end, old, new in sorted(set(spans), reverse=True):
        if end > previous or data[start:end] != old.encode('utf-8'):
            raise Task4Error('Overlapping or mismatched source span')
        data = data[:start] + new.encode('utf-8') + data[end:]
        previous = start
    return data.decode('utf-8')


def line_offsets(code):
    lines = code.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line.encode('utf-8')))
    return lines, offsets


def ordinary_comments(code):
    comments = []
    for tok in tokens(code):
        if tok.type != tokenize.COMMENT:
            continue
        if tok.start == (1, 0) and tok.string.startswith('#!'):
            continue
        if tok.start[0] <= 2 and re.search(r'coding[:=]\s*[-\w.]+', tok.string):
            continue
        comments.append(tok)
    return comments


def comment_edit(code):
    comments = ordinary_comments(code)
    if comments:
        lines, offsets = line_offsets(code)
        spans = []
        for tok in comments:
            row, col = tok.start
            endrow, endcol = tok.end
            start = offsets[row - 1] + len(lines[row - 1][:col].encode())
            end = offsets[endrow - 1] + len(lines[endrow - 1][:endcol].encode())
            spans.append((start, end, tok.string, ''))
        edited = apply_spans(code, spans)
        details = {'action': 'remove_ordinary_comments', 'comments_removed': len(comments)}
    else:
        # Keep shebang/encoding-cookie lines in their original positions.
        lines = code.splitlines(keepends=True)
        index = 0
        for i, line in enumerate(lines[:2]):
            if (i == 0 and line.startswith('#!')) or re.match(r'^\s*#.*coding[:=]\s*[-\w.]+', line):
                index = i + 1
        prefix = ''.join(lines[:index])
        if prefix and not prefix.endswith(('\n', '\r')):
            prefix += '\n'
        edited = prefix + TEMPLATE + ''.join(lines[index:])
        details = {'action': 'add_fixed_template', 'template': TEMPLATE.rstrip('\n')}
    if structural_dump(edited) != structural_dump(code):
        raise Task4Error('Comment transformation changed the AST')
    return edited, details


def snake_or_camel(name):
    if '_' in name:
        parts = name.split('_')
        return parts[0].lower() + ''.join(p[:1].upper() + p[1:] for p in parts[1:] if p)
    if re.search('[A-Z]', name):
        value = re.sub(r'([A-Z]+)([A-Z][a-z])', r'\1_\2', name)
        return re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', value).lower()
    return name + 'Value'


def naming_edit(code):
    parsed = tree(code)
    nodes = list(ast.walk(parsed))
    dynamic = {'eval', 'exec', 'globals', 'locals', 'vars', 'dir', 'getattr',
               'setattr', 'delattr', '__dict__', '__builtins__', '__all__',
               '_getframe', 'currentframe', 'getsource', '__code__',
               'co_varnames', 'f_locals', 'f_globals'}
    if any(isinstance(n, ast.TypeAlias) or (isinstance(n, ast.alias) and n.name == '*') for n in nodes):
        return code, {'reason': 'type_alias_or_star_import; naming skipped'}
    if any((isinstance(n, ast.Name) and n.id in dynamic) or
           (isinstance(n, ast.Attribute) and n.attr in dynamic) or
           (isinstance(n, ast.alias) and n.name in dynamic) for n in nodes):
        return code, {'reason': 'reflection_or_dynamic_name_access; naming skipped'}
    excluded = set(dir(builtins)) | set(keyword.kwlist) | dynamic
    for n in nodes:
        if isinstance(n, ast.arg):
            excluded.add(n.arg)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            excluded.add(n.name)
        elif isinstance(n, ast.alias):
            excluded.add(n.asname or n.name.split('.')[0])
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            excluded.update(n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            excluded.add(n.name)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            excluded.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            excluded.add(n.rest)
        elif isinstance(n, ast.JoinedStr):
            # Avoid changing debug f-string labels such as f'{value=}'.
            excluded.update(x.id for x in ast.walk(n) if isinstance(x, ast.Name))
        elif isinstance(n, ast.ClassDef):
            excluded.add(n.name)
            excluded.update(x.id for x in ast.walk(n) if isinstance(x, ast.Name))
    assigned = {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
    eligible = sorted(n for n in assigned - excluded if not n.startswith('_') and not n.isupper() and n.isascii())
    used = {tok.string for tok in tokens(code) if tok.type == tokenize.NAME} | excluded
    mapping = {}
    for name in eligible:
        candidate = snake_or_camel(name)
        if candidate == name:
            candidate = name + 'Value'
        base, number = candidate, 2
        while candidate in used or not candidate.isidentifier() or keyword.iskeyword(candidate):
            candidate = base + str(number)
            number += 1
        mapping[name] = candidate
        used.add(candidate)
    if not mapping:
        return code, {'reason': 'no_eligible_variable_names', 'rename_map': {}}
    _, offsets = line_offsets(code)
    spans = []
    for n in nodes:
        if isinstance(n, ast.Name) and n.id in mapping:
            spans.append((offsets[n.lineno - 1] + n.col_offset,
                          offsets[n.end_lineno - 1] + n.end_col_offset, n.id, mapping[n.id]))
    edited = apply_spans(code, spans)
    inverse = {v: k for k, v in mapping.items()}
    after = tree(edited)
    for n in ast.walk(after):
        if isinstance(n, ast.Name) and n.id in inverse:
            n.id = inverse[n.id]
    if ast.dump(after, include_attributes=False) != ast.dump(parsed, include_attributes=False):
        raise Task4Error('Naming transformation changed more than variable names')
    return edited, {'rename_map': mapping, 'identifier_occurrences_changed': len(spans),
                    'policy': 'consistent variable references only; one-word names gain Value'}


def black_module():
    try:
        import black
    except ImportError as exc:
        raise Task4Error('Black is missing. Install requirements_task4.txt in the Task 4 environment.') from exc
    if black.__version__ != BLACK_VERSION:
        raise Task4Error(f'Expected Black {BLACK_VERSION}; found {black.__version__}.')
    return black


def format_edit(code):
    black = black_module()
    mode = black.Mode(target_versions={black.TargetVersion.PY312}, line_length=88, string_normalization=False)
    try:
        edited = black.format_file_contents(code, fast=False, mode=mode)
    except black.NothingChanged:
        edited = code
    if structural_dump(edited) != structural_dump(code):
        raise Task4Error('Black changed AST content beyond layout; formatting candidate skipped')
    old_comments = [re.sub(r'\s', '', t.string) for t in tokens(code) if t.type == tokenize.COMMENT]
    new_comments = [re.sub(r'\s', '', t.string) for t in tokens(edited) if t.type == tokenize.COMMENT]
    if old_comments != new_comments:
        raise Task4Error('Black changed comment content/order; formatting candidate skipped')
    return edited, {'black_version': black.__version__, 'line_length': 88,
                    'target_version': 'py312', 'string_normalization': False, 'safe': True}


TRANSFORMS = {'format': format_edit, 'naming': naming_edit, 'comments': comment_edit}


def generate(originals, set_sha256):
    candidates = []
    for sid, original in originals.items():
        for kind in EDIT_TYPES:
            status, details, edited = 'CHANGED', {}, original['code']
            try:
                edited, details = TRANSFORMS[kind](original['code'])
                if edited == original['code']:
                    status = 'NO_CHANGE'
            except Exception as exc:
                status = 'GENERATION_ERROR'
                details = {'reason': type(exc).__name__ + ': ' + str(exc)[:500]}
                edited = original['code']
            candidates.append({'schema_version': 1, 'sample_id': sid + '_' + kind,
                               'original_sample_id': sid, 'pair_id': original['pair_id'],
                               'problem_id': original['problem_id'], 'label': original['label'],
                               'language': original['language'], 'generator': original.get('generator'),
                               'edit_type': kind, 'code': edited, 'code_sha256': sha(edited.encode()),
                               'original_code_sha256': original['code_sha256'],
                               'pilot_set_sha256': set_sha256, 'edit_generation_status': status,
                               'transformation': details, 'validation_status': 'NOT_RUN'})
    return candidates


def write_jsonl(path, rows):
    with Path(path).open('x', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')


def check_new_outputs(paths):
    for path in paths:
        if Path(path).exists():
            raise Task4Error('Not overwriting existing output: ' + str(path))
