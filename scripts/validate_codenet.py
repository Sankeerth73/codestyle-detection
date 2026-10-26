
import argparse
import csv
import os
import resource
import signal
import subprocess
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
IMAGE = BASE / "containers/python312.sif"
MANIFEST = BASE / "data/codenet_runtime_manifest.csv"

LIMIT_CODE = """
import os
import resource

resource.setrlimit(resource.RLIMIT_CPU, (3, 4))
resource.setrlimit(
    resource.RLIMIT_AS,
    (256 * 1024 * 1024, 256 * 1024 * 1024)
)
resource.setrlimit(
    resource.RLIMIT_FSIZE,
    (1024 * 1024, 1024 * 1024)
)

os.execv("/usr/local/bin/python", [
    "/usr/local/bin/python",
    "-I", "-B",
    "/test/program.py"
])
"""

def validate(row):
    source = Path(row["source_path"])
    sample_input = Path(row["input_path"])
    sample_output = Path(row["output_path"])

    with tempfile.TemporaryDirectory(prefix="codenet_run_") as tmp:
        tmp = Path(tmp)
        work = tmp / "work"
        work.mkdir()

        stdout_path = tmp / "stdout.txt"
        stderr_path = tmp / "stderr.txt"

        command = [
            "apptainer", "exec",
            "--userns",
            "--containall",
            "--cleanenv",
            "--net", "--network", "none",
            "--no-home",
            "--no-mount", "hostfs",
            "--bind", f"{source}:/test/program.py:ro",
            "--bind", f"{work}:/work",
            "--pwd", "/work",
            str(IMAGE),
            "python", "-I", "-c", LIMIT_CODE
        ]

        sandbox_command = command

        try:
            with (
                sample_input.open("rb") as input_file,
                stdout_path.open("wb") as stdout_file,
                stderr_path.open("wb") as stderr_file
            ):
                def limit_output_files():
                    resource.setrlimit(
                        resource.RLIMIT_FSIZE,
                        (1024 * 1024, 1024 * 1024)
                    )

                process = subprocess.Popen(
                    sandbox_command,
                    stdin=input_file,
                    stdout=stdout_file,
                    stderr=stderr_file,
                    start_new_session=True,
                    preexec_fn=limit_output_files
                )

                try:
                    return_code = process.wait(timeout=8)
                    timed_out = False

                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
                    return_code = process.returncode
                    timed_out = True

            stdout = stdout_path.read_bytes()[:1048576]
            stderr = stderr_path.read_bytes()[:4096]

        except Exception as exc:
            return {
                "problem_id": row["problem_id"],
                "submission_id": row["submission_id"],
                "status": "RUNNER_ERROR",
                "details": str(exc)[:300]
            }

        expected = sample_output.read_bytes()

        if timed_out:
            status = "TIMEOUT"
        elif return_code != 0:
            status = "RUNTIME_ERROR"
        elif stdout == expected:
            status = "PASS"
        elif stdout.split() == expected.split():
            status = "PASS_WHITESPACE_NORMALIZED"
        else:
            status = "WRONG_OUTPUT"

        return {
            "problem_id": row["problem_id"],
            "submission_id": row["submission_id"],
            "status": status,
            "details": stderr.decode(
                "utf-8", errors="replace"
            )[:300]
        }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()

    with MANIFEST.open(newline="") as file:
        rows = list(csv.DictReader(file))

    rows = rows[:args.limit]
    results = []

    for index, row in enumerate(rows, 1):
        result = validate(row)
        results.append(result)

        print(
            f"{index}/{len(rows)} "
            f"{result['problem_id']} "
            f"{result['status']}",
            flush=True
        )

    output = BASE / "results" / f"validation_{len(rows)}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)

    with output.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "problem_id",
                "submission_id",
                "status",
                "details"
            ]
        )
        writer.writeheader()
        writer.writerows(results)

    print("Results saved:", output)

if __name__ == "__main__":
    main()
