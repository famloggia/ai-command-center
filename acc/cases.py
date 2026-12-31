"""Two independent, bounded development checks on pinned public source."""
import json
import re
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from acc.current_session import ROOT, bound, require
from acc.subscription import endpoint

BASE = "358bad6cca66f44f8ab895cc48afe4ef6f903c05"
FILES = ("acc/registry.py", "acc/storage.py", "contracts/v1.py", "acc/progress.py",
         "tests/test_progress.py")
RUN = """
import json, sys, unittest
sys.path[:0] = ['.', 'tests']
from acc.progress import progress
from acc.registry import validate

def accepted(value):
    try:
        validate(dict(name="Demo", repository="org/demo", owners=["team"],
                      settings=dict(color=value)))
    except ValueError:
        return False
    return True

values = json.load(sys.stdin)
if values:
    print(json.dumps([accepted(x) for x in values]))
else:
    rows = [dict(id=1, eligible=True, release="R1", state="DONE", verified=True,
                 revision="a"*40), dict(id=2, eligible=True, release="R1 ", state="TODO")]
    try:
        score = progress(rows, "R1")["percent"]
    except ValueError:
        score = "rejected"
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.skipped or result.testsRun != 6:
        sys.exit(1)
    print(json.dumps(score))
"""


def run(root, values=None):
    child = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", RUN],
                           input=json.dumps(values), text=True, capture_output=True,
                           cwd=root, env={}, check=True, timeout=10)
    return json.loads(child.stdout)


def request(ask, name, prompt, fields):
    tag = secrets.token_hex(10)
    keys = ["ticket", *fields]
    schema = dict(type="object", required=keys, additionalProperties=False,
                  properties={k: dict(type="string") for k in keys})
    reply = ask(f"Task {name}. Echo ticket {tag} in ticket. {prompt}", schema)
    require(type(reply) is dict and reply.keys() == set(keys) and reply["ticket"] == tag)
    require(all(type(v) is str and len(v) <= 64 for v in reply.values()))
    return reply


def release(root, ask):
    path = root / "acc/progress.py"
    source = path.read_text()
    anchor = '        state = item.get("state")'
    require(source.count(anchor) == 1 and run(root) == 100)
    reply = request(ask, "release", "An incomplete issue labelled 'R1 ' is silently excluded "
                    "from R1 and progress appears complete. The importer must reject padding "
                    "without changing the original label. Choose a policy from reject, trim, "
                    "ignore. Supply a padded example in example and the canonical label R1 in valid.",
                    ["policy", "example", "valid"])
    require(reply["policy"] == "reject" and reply["example"].strip() == reply["valid"]
            and reply["example"] != reply["valid"] and reply["valid"] == "R1")
    guard = ('        if item["release"] != item["release"].strip():\n'
             '            raise ValueError("padded release")\n')
    path.write_text(source.replace(anchor, guard + anchor))
    require(run(root) == "rejected")
    return "release: reproduced false 100%, rejected padding, six tests passed twice"


def colors(root, ask):
    fields = ["valid", "short", "long", "nonhex"]
    reply = request(ask, "colors", "Design four test inputs for a color validator requiring "
                    "a # followed by exactly six hexadecimal digits. Include the # in every "
                    "value. valid uses uppercase and lowercase hex letters, short has five "
                    "hex digits, long seven, nonhex has six characters including G.", fields)
    values = [reply[k] for k in fields]
    require(all(re.fullmatch(r"#[a-zA-Z0-9]{5,7}", v) for v in values))
    require(re.search("[a-f]", values[0]) and re.search("[A-F]", values[0])
            and "G" in values[3])
    path = root / "acc/registry.py"
    source = path.read_text()
    anchor = "#[a-fA-F0-9]{6}"
    expected = [True, False, False, False]
    require(source.count(anchor) == 1 and run(root, values) == expected)
    for i, pattern in enumerate(("#[a-fA-F0-9]{5,6}", "#[a-fA-F0-9]{6,7}",
                                 "#[a-zA-Z0-9]{6}"), 1):
        path.write_text(source.replace(anchor, pattern))
        changed = expected.copy()
        changed[i] = True
        require(run(root, values) == changed)
    return "colors: four inputs validated, three distinct mutations detected"


def isolated(case, ask):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name in FILES:
            path = root / name
            path.parent.mkdir(exist_ok=True)
            data = subprocess.check_output(["git", "show", BASE + ":" + name], cwd=ROOT, timeout=5)
            path.write_bytes(data)
        for package in ("acc", "contracts"):
            (root / package / "__init__.py").touch()
        return case(root, ask)


def main():
    if sys.argv[1:] != ["--isolated"]:
        sys.exit("Use --isolated for two subscription-backed tasks")
    with bound() as recheck:
        for case in (release, colors):
            with endpoint(recheck) as client:
                result = isolated(case, client.ask)
            recheck()
            print("PASS", result, flush=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete cases. No automatic retry.")
