"""Local portfolio launcher. Default to synthetic data."""
import argparse
import json
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from contracts.v1 import require, unique_fields


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--config", type=Path, default=ROOT / "settings.example.json")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--private-store", type=Path)
    args = parser.parse_args()
    with args.config.open("rb") as stream:
        raw = stream.read(4097)
    require(len(raw) <= 4096, "oversize settings")
    config = json.loads(raw, object_pairs_hook=unique_fields)
    require(type(config) is dict and set(config) == {"version", "port"}
            and type(config["version"]) is int and config["version"] == 1
            and type(config["port"]) is int and 0 <= config["port"] <= 65535, "invalid settings")
    flags = ["acc.portfolio"]
    if args.private_store is None:
        flags.append("--demo")
    else:
        store = args.private_store
        require(store.is_absolute() and not store.resolve().is_relative_to(ROOT), "external store required")
        flags.extend(["--store", str(store)])
    if args.check:
        flags.append("--check")
    flags.extend(["--port", str(config["port"])])
    sys.argv = flags
    runpy.run_module("acc.portfolio", run_name="__main__")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, RuntimeError, ImportError):
        sys.exit("STOP check local settings, installation and Python runtime.")
