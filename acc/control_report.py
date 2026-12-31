"""Generate a read-only replay of local counter acknowledgements."""
import argparse
import json
import sys
from pathlib import Path

from acc.control import run

HERE = Path(__file__).parent


def render(raw):
    report = run(raw)
    return (HERE / "control_report.html").read_text(encoding="utf-8").replace(
        "__HISTORY__", json.dumps(report["history"]).replace("<", "\\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        page = render(sys.stdin.buffer.read())
        with args.output.open("x", encoding="utf-8") as file:
            file.write(page)
    except (ValueError, KeyError, TypeError, RecursionError, RuntimeError, OverflowError, OSError):
        sys.exit("STOP check the local rehearsal and choose a new output file.")
