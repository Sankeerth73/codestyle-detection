#!/usr/bin/env python3
"""Task 3 only: check unchanged human/AI pairs against the shared sample tests.

Dry-run works on Mac. Execution requires a Slurm job on Linux and Apptainer.
This replaces the missing Task 3 script; the PDF's later `edits` subcommand
is not implemented here. Only Python's standard library is required.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

PASS = {'PASS', 'PASS_WHITESPACE_NORMALIZED'}


class CheckError(Exception):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_records(path):
    rows = {}
    for line_number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError as exc:
            raise CheckError(f'{path}:{line_number}: invalid JSON: {exc}') from exc
        if not isinstance(r, dict):
            raise CheckError(f'{path}:{line_number}: expected an object')
        pid = r.get('problem_id')
        if not isinstance(pid, str) or not re.fullmatch(r'p\d{5}', pid):
            raise CheckError(f'{path}:{line_number}: invalid problem_id')
        if pid in rows:
            raise CheckError(f'{path}: duplicate problem_id {pid}')
        if not isinstance(r.get('code'), str) or not r['code'].strip():
            raise CheckError(f'{path}:{line_number}: missing solution code')
        rows[pid] = r
    if not rows:
        raise CheckError(f'{path}: empty dataset')
    return rows


def load_pairs(args):
    humans = read_records(args.human)
    ais = {}
    for path in args.ai:
        for pid, row in read_records(path).items():
            if pid in ais:
                raise CheckError(f'Problem {pid} appears in more than one AI file.')
            if row.get('label', 'machine') != 'machine':
                raise CheckError(f'Unexpected AI label for {pid}')
            if row.get('language', 'Python').lower() not in ('python', 'python3', 'python 3'):
                raise CheckError(f'Unexpected AI language for {pid}')
            ais[pid] = (row, path)
    if len(ais) != args.expected_pairs:
        raise CheckError(f'Expected {args.expected_pairs} distinct AI problems; found {len(ais)}.')
    pairs = []
    for pid, (ai, ai_path) in ais.items():
        if pid not in humans:
            raise CheckError('Missing human solution: ' + pid)
        h = humans[pid]
        if h.get('label') != 'human' or h.get('language', '').lower() not in ('python', 'python3', 'python 3'):
            raise CheckError('Unexpected human label or language: ' + pid)
        if h.get('source_sha256') and sha(h['code'].encode()) != h['source_sha256']:
            raise CheckError('Human code hash mismatch: ' + pid)
        if ai.get('submission_id') and ai['submission_id'] != h.get('submission_id'):
            raise CheckError('Human/AI submission pairing differs: ' + pid)
        input_path = args.tests / pid / 'input.txt'
        output_path = args.tests / pid / 'output.txt'
        if not input_path.is_file() or not output_path.is_file():
            raise CheckError('Missing sample input or output file: ' + pid)
        pairs.append({'problem_id': pid, 'human': h, 'ai': ai, 'ai_file': str(ai_path),
                      'input_path': input_path, 'output_path': output_path,
                      'input': input_path.read_bytes(), 'expected': output_path.read_bytes()})
    return pairs


def compare(actual, expected):
    # Matches the project's Week 1 validator: exact bytes, then whitespace tokens.
    if actual == expected:
        return 'PASS'
    if actual.split() == expected.split():
        return 'PASS_WHITESPACE_NORMALIZED'
    return 'WRONG_OUTPUT'


def launcher(cpu_seconds, memory_mb, output_bytes):
    return f'''import os, resource, sys
resource.setrlimit(resource.RLIMIT_CPU, ({cpu_seconds}, {cpu_seconds + 1}))
resource.setrlimit(resource.RLIMIT_AS, ({memory_mb * 1024**2}, {memory_mb * 1024**2}))
resource.setrlimit(resource.RLIMIT_FSIZE, ({output_bytes}, {output_bytes}))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
os.execv(sys.executable, [sys.executable, '-I', '-B', '/task/program.py'])
'''


class Runner:
    def __init__(self, args):
        if sys.platform != 'linux' or not os.environ.get('SLURM_JOB_ID'):
            raise CheckError('Execution needs an RC Slurm compute job on Linux. --dry-run works on your laptop.')
        self.exe = shutil.which('apptainer')
        if not self.exe:
            raise CheckError('Apptainer is not available in this RC session.')
        self.args = args
        self.image = args.image.resolve()
        if not self.image.is_file():
            raise CheckError('Missing Python container: ' + str(self.image))
        self.env = {k: v for k, v in os.environ.items()
                    if k in ('PATH', 'HOME', 'USER', 'LOGNAME', 'TMPDIR', 'LANG')}
        # Do not inherit API keys or APPTAINER_BIND/SINGULARITYENV_* overrides.
        self.metadata = {'image': str(self.image), 'image_sha256': self.file_sha(),
                         'apptainer_version': subprocess.check_output([self.exe, 'version'], env=self.env, text=True, timeout=10).strip()}

    def file_sha(self):
        digest = hashlib.sha256()
        with self.image.open('rb') as f:
            for data in iter(lambda: f.read(1024 * 1024), b''):
                digest.update(data)
        return digest.hexdigest()

    def run(self, code, data):
        import resource
        a = self.args
        with tempfile.TemporaryDirectory(prefix='task3_') as temp:
            root = Path(temp)
            task, work = root / 'task', root / 'work'
            task.mkdir(); work.mkdir()
            (task / 'program.py').write_bytes(code.encode('utf-8'))
            (task / 'runner.py').write_text(launcher(a.cpu_seconds, a.memory_mb, a.output_bytes), encoding='utf-8')
            command = [self.exe, 'exec', '--userns', '--containall', '--cleanenv', '--no-eval',
                       '--net', '--network', 'none', '--no-home',
                       '--no-mount', 'hostfs,bind-paths,cwd',
                       '--bind', str(task) + ':/task:ro', '--bind', str(work) + ':/work',
                       '--pwd', '/work', str(self.image), 'python', '-I', '-B', '/task/runner.py']
            stdout_path, stderr_path = root / 'stdout', root / 'stderr'
            def host_limits():
                resource.setrlimit(resource.RLIMIT_FSIZE, (a.output_bytes, a.output_bytes))
            started = time.monotonic()
            with (root / 'stdin').open('wb') as f:
                f.write(data)
            with (root / 'stdin').open('rb') as stdin, stdout_path.open('wb') as out, stderr_path.open('wb') as err:
                proc = subprocess.Popen(command, cwd=str(root), env=self.env, stdin=stdin,
                                        stdout=out, stderr=err, start_new_session=True, preexec_fn=host_limits)
                timed_out = False
                try:
                    proc.wait(timeout=a.wall_seconds)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=5)
            return {'returncode': proc.returncode, 'timed_out': timed_out,
                    'seconds': round(time.monotonic() - started, 4),
                    'stdout': stdout_path.read_bytes(), 'stderr': stderr_path.read_bytes(),
                    'output_limit_reached': stdout_path.stat().st_size >= a.output_bytes or stderr_path.stat().st_size >= a.output_bytes}

    def preflight(self):
        # Use a harmless probe before interpreting any candidate's failure as a code failure.
        marker = '__TASK3_PROBE_OK__'
        result = self.run("import sys; print('" + marker + "'); print(sys.version.split()[0])", b'')
        lines = result['stdout'].decode(errors='replace').splitlines()
        if result['timed_out'] or result['returncode'] or not lines or lines[0] != marker:
            raise CheckError('Container preflight failed; no dataset code was run. ' + result['stderr'].decode(errors='replace')[:1000])
        self.metadata['python_version'] = lines[1]
        if not lines[1].startswith('3.12.'):
            raise CheckError('Expected Python 3.12 to match the Week 1 runner; found ' + lines[1])


def evaluate(runner, row, test):
    r = runner.run(row['code'], test['input'])
    stderr = r.pop('stderr').decode('utf-8', errors='replace')
    actual = r.pop('stdout')
    if re.search(r'(?m)^(FATAL|ERROR):', stderr):
        raise CheckError('Container infrastructure error; this run must not be treated as a solution failure. ' + stderr[:1000])
    if r['timed_out'] or r['returncode'] in (-signal.SIGXCPU, 128 + signal.SIGXCPU):
        status = 'TIMEOUT'
    elif r['output_limit_reached']:
        status = 'OUTPUT_LIMIT'
    elif r['returncode']:
        status = 'SYNTAX_ERROR' if 'SyntaxError:' in stderr or 'IndentationError:' in stderr or 'TabError:' in stderr else 'RUNTIME_ERROR'
    else:
        status = compare(actual, test['expected'])
    return dict(r, status=status, stdout_sha256=sha(actual), stderr=stderr[:4096],
                stdout_preview=actual[:1024].decode('utf-8', errors='replace'))


def kept_record(pair, who, check):
    original = pair[who]
    return {'schema_version': 1, 'sample_id': pair['problem_id'] + '_' + who,
            'pair_id': pair['problem_id'], 'problem_id': pair['problem_id'],
            'language': 'Python', 'label': 'human' if who == 'human' else 'machine',
            'generator': None if who == 'human' else original.get('generator', original.get('model_returned', original.get('model', 'unknown'))),
            'code': original['code'], 'code_sha256': sha(original['code'].encode()),
            'validation_status': check['status'], 'validation_scope': 'one supplied sample input/output file pair',
            'sample_input_sha256': sha(pair['input']), 'sample_output_sha256': sha(pair['expected']),
            'original_record': original}


def validate(pairs, runner):
    log, kept = [], []
    for index, pair in enumerate(pairs, 1):
        checks = {who: evaluate(runner, pair[who], pair) for who in ('human', 'ai')}
        keep = all(c['status'] in PASS for c in checks.values())
        log.append({'problem_id': pair['problem_id'], 'ai_file': pair['ai_file'],
                    'generator': pair['ai'].get('generator'), 'kept': keep,
                    'previous_ai_status': pair['ai'].get('validation_status'),
                    'input_sha256': sha(pair['input']), 'expected_output_sha256': sha(pair['expected']),
                    'human_code_sha256': sha(pair['human']['code'].encode()),
                    'ai_code_sha256': sha(pair['ai']['code'].encode()), **checks})
        if keep:
            kept.extend(kept_record(pair, who, checks[who]) for who in ('human', 'ai'))
        print(f"{index}/{len(pairs)} {pair['problem_id']}: human {checks['human']['status']}; AI {checks['ai']['status']}; {'KEEP' if keep else 'DROP'}", flush=True)
    return log, kept


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['tests'])
    parser.add_argument('--human', type=Path, default=Path('pilot_human.jsonl'))
    parser.add_argument('--ai', nargs='+', type=Path, default=[Path('ai_gpt.jsonl'), Path('ai_qwen.jsonl')])
    parser.add_argument('--tests', type=Path, default=Path('tests'))
    parser.add_argument('--image', type=Path, default=Path('../containers/python312.sif'))
    parser.add_argument('--out-dir', type=Path, default=Path('.'))
    parser.add_argument('--expected-pairs', type=int, default=24)
    parser.add_argument('--cpu-seconds', type=int, default=3)
    parser.add_argument('--wall-seconds', type=float, default=8)
    parser.add_argument('--memory-mb', type=int, default=256)
    parser.add_argument('--output-bytes', type=int, default=1024 * 1024)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        if (min(args.cpu_seconds, args.memory_mb, args.output_bytes, args.expected_pairs) <= 0
                or not math.isfinite(args.wall_seconds) or args.wall_seconds <= 0):
            raise CheckError('Limits and expected-pairs must be positive.')
        pairs = load_pairs(args)
        print(f'Inputs verified: {len(pairs)} human/AI pairs; {2 * len(pairs)} programs; {len(pairs)} sample input/output pairs.')
        print('Comparison: exact bytes, then whitespace tokens (same rule as Week 1).')
        if args.dry_run:
            print('Dry run complete. No solution execution and no result files written.')
            return 0
        names = ('pilot_set.jsonl', 'validation_results.jsonl', 'validation_summary.json')
        for name in names:
            if (args.out_dir / name).exists():
                raise CheckError('Not overwriting existing results: ' + str(args.out_dir / name) + '. Use a new --out-dir.')
        runner = Runner(args)
        runner.preflight()
        log, kept = validate(pairs, runner)
        summary = {'completed_at_utc': datetime.now(timezone.utc).isoformat(), 'pairs_checked': len(pairs),
                   'pairs_kept': len(kept) // 2, 'pairs_dropped': len(pairs) - len(kept) // 2,
                   'human_status_counts': dict(Counter(r['human']['status'] for r in log)),
                   'ai_status_counts': dict(Counter(r['ai']['status'] for r in log)),
                   'runner': runner.metadata,
                   'limits': {k: getattr(args, k) for k in ('cpu_seconds', 'wall_seconds', 'memory_mb', 'output_bytes')},
                   'inputs': [{'path': str(p), 'sha256': sha(p.read_bytes())} for p in [args.human] + args.ai],
                   'comparison': 'exact bytes, then whitespace tokens; no numeric tolerance',
                   'scope': 'Supplied Week 1 sample files only; passing does not establish full correctness.'}
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for name, rows in ((names[0], kept), (names[1], log)):
            with (args.out_dir / name).open('x', encoding='utf-8') as f:
                for row in rows:
                    f.write(json.dumps(row, ensure_ascii=False) + '\n')
        with (args.out_dir / names[2]).open('x', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False); f.write('\n')
        print(f"Kept {summary['pairs_kept']}/{len(pairs)} pairs. Results saved in {args.out_dir.resolve()}.")
        if summary['pairs_kept'] < 20:
            print('Fewer than 20 pairs is allowed for this pilot. Report the actual counts; preserve failed AI answers.')
        return 0
    except (CheckError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print('CHECKER ERROR: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
