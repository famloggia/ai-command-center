"""Generate a self-contained, local team planning page."""
import argparse
import json
import sys
from pathlib import Path

from acc.sizing import recommend
from acc.team import from_dict
from contracts.v1 import require, unique_fields

HERE = Path(__file__).parent
DEMO = HERE.parent / "tests" / "fixtures" / "sizing.json"


def render(raw=None):
    data = json.loads(DEMO.read_bytes() if raw is None else raw, object_pairs_hook=unique_fields)
    require(type(data) is dict and set(data) == {"team", "work"}, "invalid scenario")
    team = from_dict(data["team"])
    work = data["work"]
    result = recommend(team, work)
    # This editor groups developers and supports one direct slot per specialist role.
    lifetimes = {}
    for member in team.members:
        require(not member.subagent, "nested plans require a separate editor")
        if member.role in lifetimes:
            require(member.role == "developer" and lifetimes[member.role] == member.lifetime,
                    "ambiguous group")
        lifetimes[member.role] = member.lifetime
    payload = dict(demo=raw is None, sizing=result, lives=lifetimes, ceiling=work["token_budget"])

    def safe_numbers(value):
        if type(value) is int:
            require(abs(value) < 2 ** 53, "unsafe browser integer")
        elif type(value) is list:
            for element in value:
                safe_numbers(element)
        elif type(value) is dict:
            for element in value.values():
                safe_numbers(element)

    safe_numbers(payload)
    html = (HERE / "team_ui.html").read_text(encoding="utf-8")
    script = (HERE / "team_ui.js").read_text(encoding="utf-8")
    return html.replace("__SCRIPT__", script).replace("__PLAN__", json.dumps(payload).replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", help="use synthetic data instead of standard input")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    page = render(None if args.demo else sys.stdin.buffer.read())
    with args.output.open("x", encoding="utf-8") as file:
        file.write(page)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, RecursionError, OSError):
        sys.exit("STOP check the flat team scenario and choose a new output file.")
