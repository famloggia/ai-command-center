"""Bounded development task. Apply only reviewed edits to a disposable snapshot."""
import ast
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from acc.current_session import ROOT, bound, require
from acc.subscription import endpoint

FIELDS = ("initialize", "condition", "remember")
SCHEMA = dict(type="object", additionalProperties=False, required=list(FIELDS),
              properties={key: dict(type="string") for key in FIELDS})
# Pin the exercise so later production changes cannot alter the benchmark.
FIXTURE = "53784c53ec7553cf6460a22f8fa784801c49cdae"
SOURCE = "acc/progress.py"
FILES = (SOURCE, "tests/test_progress.py", "tests/test_hierarchy_trial.py")
# Never run provider-authored text. Only these reviewed edits can be applied.
EDITS = dict(initialize="checked = set()", condition="key is not None and key not in checked",
             remember="checked.update(path)")
ANCHORS = ("    for key in parents:\n", "        while key is not None:\n",
           '            key = by_id[key].get("parent")\n')
RUNNER = """
import json, sys, unittest
sys.path[:0] = ['.', 'tests']
from acc.progress import progress
from test_hierarchy_trial import measure
suite = unittest.defaultTestLoader.discover('tests')
result = unittest.TextTestRunner().run(suite)
if not result.wasSuccessful() or result.skipped or result.testsRun < 8:
    sys.exit(1)
print(json.dumps([measure(progress), result.testsRun]))
"""


def candidate(source, proposal):
    require(type(proposal) is dict and proposal.keys() == EDITS.keys())
    for key, expected in EDITS.items():
        value = proposal[key]
        require(type(value) is str and len(value) <= 100)
        require(ast.dump(ast.parse(value.strip())) == ast.dump(ast.parse(expected)))
    first, loop, last = ANCHORS
    require(all(source.count(a) == 1 for a in ANCHORS))
    return (source.replace(first, "    " + EDITS["initialize"] + "\n" + first)
            .replace(loop, "        while " + EDITS["condition"] + ":\n")
            .replace(last, last + "        " + EDITS["remember"] + "\n"))


def benchmark(root):
    result = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", RUNNER],
                            cwd=root, env={}, capture_output=True, timeout=10, check=True)
    return json.loads(result.stdout)


def trial(ask, report):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name in FILES:
            path = root / name
            path.parent.mkdir(exist_ok=True)
            data = subprocess.check_output(["git", "show", FIXTURE + ":" + name], cwd=ROOT, timeout=5)
            path.write_bytes(data)
        (root / "acc/__init__.py").touch()
        path = root / SOURCE
        source = path.read_text()
        before, count = benchmark(root)
        require(before > 512)
        report("Baseline", before, count)
        fragment = source[source.index(ANCHORS[0]):source.index("    return {k: row")]
        proposal = ask(
            "Optimize this Python parent traversal to linear time. Preserve cycle and missing "
            "parent checks. Return three single-line Python snippets as JSON strings. "
            "initialize: create an empty set named checked before the outer loop. "
            "condition: just the while expression (retain the original predicate first, "
            "then exclude already checked keys using not in). "
            "remember: after each successful walk use the checked set's update method "
            "to record the path. Do not include indentation or markdown.\n" + fragment, SCHEMA)
        path.write_text(candidate(source, proposal))
        after, passed = benchmark(root)
        require(passed == count and after <= 512)
        report("Candidate", after, passed)
        return before, after


def main():
    if sys.argv[1:] != ["--isolated"]:
        sys.exit("Use --isolated for a single subscription-backed task.")
    with bound() as recheck, endpoint(recheck) as client:
        trial(client.ask, lambda label, visits, count:
              print(label, visits, "parent reads,", count, "tests passed", flush=True))
        recheck()
    print("PASS isolated development task, disposable copy removed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, SyntaxError,
            IndexError, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP unverified task. No retry or application to the checkout.")
