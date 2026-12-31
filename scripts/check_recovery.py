"""Reopen an isolated synthetic dispatch journal for every recovery step."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from acc.dispatch import apply
from contracts.v1 import require

FIXTURE = Path(__file__).resolve().parents[1] / "tests/fixtures/dispatch.json"


def scenario():
    data = json.loads(FIXTURE.read_bytes())
    data["plan"]["recovery"] = True
    return data


def observation(job, seq, now, outcome="failed_clean", **changes):
    source = dict(**job, read_at=now, project_id="project_demo", state="DOING",
                  closed=False, outcome=outcome, revision=None, control="running")
    event = dict(**job, seq=seq, action="reconcile", now=now, worker="lost",
                 heartbeat=0, output="none", revision=None, source=source)
    event.update(changes)
    return event


def demo(path):
    def send(data, create=False):
        with closing(sqlite3.connect(path)) as db:
            report = apply(db, json.dumps(data), create=create)
        require(not report["activation_authorized"] and report["states"][2] == "dependencies",
                "unexpected activation")
        return report

    job = send(scenario(), True)["pending"]
    rows = []

    def step(event, expected):
        report = send(dict(events=[event]))
        receipt, = report["results"]
        result = receipt["result"]
        require(result == expected and report["states"][1] != "DONE", "unexpected recovery")
        rows.append(dict(step=len(rows)+1, result=result, reason=receipt.get("reason"),
                         state=report["states"][1]))
        return report["pending"]

    step(observation(job, 2, 30, "active", worker="present"), "hold")
    step(observation(job, 3, 31, source=None), "hold")
    failure = observation(job, 4, 32)
    retry = step(failure, "retry")
    require(retry != job and step(failure, "duplicate") == retry, "duplicate retry")
    step(observation(job, 5, 33), "stale")
    step(observation(retry, 6, 65), "manual")
    step(dict(seq=7, action="dispatch"), "manual")
    return rows


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(demo(Path(directory) / "sample.sqlite"), indent=2))
