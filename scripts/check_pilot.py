"""One developer, two fixed marker routes. No inference or remote writes."""
import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from acc.current_session import bound, require
from acc.resources import sample
from acc.sizing import recommend
from acc.team import from_dict
from scripts.check_recovery import demo
from scripts.check_resilience import network_drill
from scripts.check_sessions import A, B, pilot

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/sizing.json"


def plan(project, serial):
    scenario = json.loads(FIXTURE.read_bytes())
    team, work = scenario["team"], scenario["work"]
    team["project_id"] = work["project_id"] = project
    require(work["owner_limit"] == 1)
    if serial:
        work["tasks"][2]["depends"] = [2]
    result = recommend(from_dict(team), work)
    require(result["current_developers"] == result["recommended_developers"] == 1)
    require(all("owner_limit" in row["excluded_by"] for row in result["alternatives"]
                if row["developers"] > 1))
    return dict(developers=result["recommended_developers"], waves=result["waves"])


def run(check):
    projects = [A.session.project_id, B.session.project_id]
    require(len(set(projects)) == 2)
    plans = [plan(project, i == 1) for i, project in enumerate(projects)]
    network_drill()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        steps = demo(root / "recovery.sqlite")
        counts = pilot(root, check)
        require(counts == [6, 6])
        metrics = sample()
        require(metrics["active_processes"] == 1 and metrics["cpu_percent"] is not None
                and metrics["rss_bytes"] is not None)
    return dict(scope="local-markers", plans=plans, verified_events=counts,
                runner=dict(cpu_percent=metrics["cpu_percent"], rss_bytes=metrics["rss_bytes"]),
                simulated_recovery=[step["result"] for step in steps],
                simulated_sync="restart-from-first-page", measured_tokens=None,
                independent_agent_handoff=False, accepted=False)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        with bound() as recheck:
            report = run(recheck)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError, StopIteration,
            sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete pilot. No retry.")
