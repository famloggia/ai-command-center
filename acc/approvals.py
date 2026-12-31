"""Generate an offline approval rehearsal for one simulated dispatch."""
import argparse
import json
import sys
from pathlib import Path

from acc.dispatch import Router, parse
from acc.scheduler import fields
from contracts.v1 import require

HERE = Path(__file__).parent
DEMO = HERE.parent / "tests" / "fixtures" / "dispatch.json"
# The editor's three preferences map to increasingly broad automatic scopes.
SCOPES = {"review": [], "read": ["inspect"], "draft": ["inspect", "draft"]}
CAPABILITIES = {"develop": ["inspect", "draft", "check"],
                "test": ["inspect", "check"], "review": ["inspect", "draft"]}


def render(raw=None, *, ttl=60, limit=3):
    require(type(ttl) is int and 1 <= ttl <= 3600 and
            type(limit) is int and 1 <= limit <= 100, "invalid limits")
    scenario = parse(DEMO.read_bytes() if raw is None else raw)
    fields(scenario, "plan events")
    require(scenario["events"] == [{"seq": 1, "action": "dispatch"}]
            and type(scenario["events"][0]["seq"]) is int, "expected initial dispatch")
    router = Router(scenario["plan"], "demo")
    receipt = router.step(scenario["events"][0])
    require(receipt["result"] == "assigned", "no eligible assignment")
    slot, issue = receipt["slot"], receipt["issue"]
    operation = router.tasks[issue]["operation"]
    # Omit project, account, agent and correlation identifiers from the page.
    model = dict(slot=slot, issue=issue, role=router.team.members[slot - 1].role,
                 allowed=CAPABILITIES[operation], scopes=SCOPES, ttl=ttl, limit=limit)
    html = (HERE / "approvals.html").read_text(encoding="utf-8")
    script = (HERE / "approvals.js").read_text(encoding="utf-8")
    return html.replace("__SCRIPT__", script).replace("__MODEL__", json.dumps(model))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--ttl", type=int, default=60)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    page = render(None if args.demo else sys.stdin.buffer.read(), ttl=args.ttl, limit=args.limit)
    with args.output.open("x", encoding="utf-8") as file:
        file.write(page)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError, OSError):
        sys.exit("STOP check the simulated dispatch, limits and output name.")
