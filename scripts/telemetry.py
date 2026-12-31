"""Local daily exports and manual detail retention for the authorized relay."""
import argparse
import json
import sys
from pathlib import Path

from acc.journal import journal
from acc.retention import compact, export, preview


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("preview", "compact"):
        actions.add_parser(name, allow_abbrev=False).add_argument("--keep-days", type=int, required=True)
    actions.add_parser("export").add_argument("destination", type=Path)
    args = parser.parse_args()
    with journal(readonly=True) as history:
        if args.action == "export":
            print("Daily rows exported", export(history, args.destination))
            return
        plan = preview(history, args.keep_days)
        print(json.dumps(plan))
    if args.action == "preview" or not (plan["events"] or plan["receipts"]):
        return
    if not sys.stdin.isatty():
        sys.exit("STOP interactive confirmation required")
    phrase = "PURGE " + plan["revision"]
    answer = input("Keep daily totals and permanently remove selected detail. Type " + phrase + " to proceed: ")
    if answer != phrase:
        sys.exit("Cancelled")
    with journal() as history:
        compact(history, args.keep_days, answer)
    print("Daily totals verified and detail removed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, TypeError, ValueError, EOFError, KeyboardInterrupt):
        sys.exit("STOP telemetry operation incomplete. Review local state before proceeding.")
