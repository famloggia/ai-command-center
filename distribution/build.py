"""Build the offline portfolio archive from a reviewed file list."""
import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from installer import LOCK, check, validate

MODULES = """__init__ adapter alerts approvals bridge codex_probe collector console costs
current_session dashboard dispatch evidence github github_sync journal lifecycle portfolio
progress provider_sdk recovery registry resources rollup scheduler sizing storage team team_ui usage"""
ASSETS = "approvals.html approvals.js console.html portfolio.html team_ui.html team_ui.js usage.html"


def sources():
    names = [f"acc/{name}.py" for name in MODULES.split()]
    names.extend("acc/" + asset for asset in ASSETS.split())
    names.extend(["contracts/__init__.py", "contracts/v1.py",
                  "tests/fixtures/dispatch.json", "tests/fixtures/sizing.json"])
    entries = {name: HERE.parent / name for name in names}
    entries.update({name: HERE / name for name in ("run.py", "settings.example.json")})
    data = {}
    for name, path in entries.items():
        check(path.resolve(strict=True) == path and path.is_file())
        data[name] = path.read_bytes()
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--write-lock", action="store_true")
    args = parser.parse_args()
    data = sources()
    pins = {name: hashlib.sha256(raw).hexdigest() for name, raw in data.items()}
    if args.write_lock:
        config = dict(format=1, python_min=[3, 9], sqlite_min=[3, 24, 0], packages=[], files=pins)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(json.dumps(config, sort_keys=True, indent=2) + "\n")
        return
    raw = (HERE / LOCK).read_bytes()
    check(validate(json.loads(raw)) == pins)
    data[LOCK] = raw
    data["__main__.py"] = (HERE / "installer.py").read_bytes()
    with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
        with zipfile.ZipFile(out, "w") as archive:
            for name in sorted(data):
                archive.writestr(zipfile.ZipInfo(name), data[name])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError):
        sys.exit("STOP check locked files, runtime and new output name.")
