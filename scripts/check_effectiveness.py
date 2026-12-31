"""Measure two serial runs of the same offline isolation tests on one revision."""
import json
import re
import resource
import subprocess
import sys
import time
from pathlib import Path

from acc.effectiveness import compare

ROOT = Path(__file__).resolve().parents[1]


def revision():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()
    if git("status", "--porcelain"):
        sys.exit("STOP dirty checkout")
    return git("rev-parse", "HEAD")


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def measure():
    before, start = cpu(), time.monotonic_ns()
    run = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests",
                          "-p", "test_isolation.py", "-v"], cwd=ROOT, text=True, capture_output=True)
    elapsed = (time.monotonic_ns() - start) // 1000000
    used = round(1000 * (cpu() - before))
    tests = re.findall(r"^(test_\w+) .* \.\.\. ok$", run.stderr, re.M)
    if run.returncode or not tests or not run.stderr.rstrip().endswith("\nOK") or (
            len(set(tests)) != len(tests) or f"Ran {len(tests)} tests in " not in run.stderr):
        sys.exit("STOP incomplete isolation tests")
    return tests, dict(elapsed_ms=elapsed, cpu_ms=used)


def benchmark():
    sha = revision()
    tests, baseline = measure()
    if revision() != sha:
        sys.exit("STOP changed revision")
    repeated, sample = measure()
    if repeated != tests or revision() != sha:
        sys.exit("STOP changed workload")
    return dict(mode="local_serial_tests", revision=sha, baseline=baseline, sample=sample,
                metrics=compare(len(tests), baseline, sample), provider_tokens=None,
                independent_review="not_measured", parallel_execution_verified=False)


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
