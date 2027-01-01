"""One local pilot, real fixed markers, synthetic peer and usage. No inference."""
import http.client
import json
import secrets
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from acc.automatic import run_project
from acc.collector import resume
from acc.current_session import bound, require
from acc.journal import journal
from acc.sizing import recommend
from acc.team import from_dict
from acc.usage import FIELDS, summary, task_usage
from scripts.check_disconnect import MissingAck, check_backlog, must_deny, phase, prompt
from scripts.check_pilot import FIXTURE
from scripts.check_sessions import A, B, frames

NEW = replace(A, task_id="task_new", correlation_id="corr_new")
COUNTERS = {B: (11, 3, 0, 0), NEW: (17, 5, 2, 0)}
ORDER = [("orchestrator", "run_marker"), ("start", "marker"), ("stdout", "acc-ready"),
         ("end", "0"), ("developer", "marker_finished")]


def sizing(grants):
    scenario = json.loads(FIXTURE.read_bytes())
    team, work = scenario["team"], scenario["work"]
    project = grants[0].session.project_id
    require(all(g.session.project_id == project for g in grants))
    team["project_id"] = work["project_id"] = project
    team["members"][1]["agent_id"] = grants[0].session.agent_id
    require(work["owner_limit"] == 1)
    work["tasks"] = [dict(id=i, depends=[i-1] if i > 1 else [], points=1,
                          parallel=False, risk="normal", tokens=None)
                     for i in range(1, len(grants)+1)]
    plan = recommend(from_dict(team), work)
    require(plan["current_developers"] == plan["recommended_developers"] == 1
            and plan["waves"] == len(grants))
    return dict(developers=plan["recommended_developers"], waves=plan["waves"],
                provisional=plan["provisional"])


class Peer:
    """A fresh fixture per ticket. Never open a subscription endpoint."""

    def __init__(self, grant):
        self.thread = secrets.token_hex(16)
        self.grant = grant
        self.answers = frames(grant, grant)
        self.usage = {}

    def ask(self, message):
        answer = next(self.answers)
        expected = dict(answer)
        if expected["action"] == "acknowledged":
            del expected["action"]
            expected.update(phase="finish", exitCode=0)
        data, _ = json.JSONDecoder().raw_decode(message[message.index("{"):])
        require(data == expected)
        if answer["action"] == "acknowledged":
            if self.grant == A:
                raise MissingAck
            self.usage = dict(zip(FIELDS, COUNTERS[self.grant]))
        return answer


def verify(history, grant, run_id, seq, state, cursor=0):
    rows = resume(history, grant.session, cursor)
    lost = grant == A
    last = ("error", "disconnected") if lost else ("orchestrator", "acknowledged")
    require(phase(history, grant, seq) == state)
    require([(r["kind"], r["detail"]) for r in rows] == ORDER + [last])
    _, task, corr = history.keys(grant)
    for position, row in enumerate(rows, 1):
        require(row["position"] == position and row["task_id"] == "task_" + task.hex()[:40]
                and row["correlation_id"] == "corr_" + corr.hex()[:40])
    detail = task_usage(history, grant, run_id)
    if lost:
        require(detail is None)
    else:
        expected = dict(zip(FIELDS, COUNTERS[grant]))
        require(detail == expected)
        totals = summary(history, grant.session.project_id, grant.session)
        require(totals["receipts"] == 1 and
                all(totals["metrics"][key]["total"] == value for key, value in expected.items()))
    return rows


def run(check, decide):
    plans = [sizing([A, NEW]), sizing([B])]
    check_backlog()
    run_id = "run_" + secrets.token_hex(12)
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()

        def dispatch(grant):
            with journal(root) as history:
                run_project(Peer(grant), check, lambda _: None, history, grant, run_id)

        try:
            dispatch(A)
        except MissingAck:
            pass
        else:
            raise RuntimeError("expected lost acknowledgment")
        project = A.session.project_id
        with journal(root) as history:
            require(history.pending(project) == (1, "result"))
            original = verify(history, A, run_id, 1, "result")
            for grant in (A, NEW):
                must_deny(lambda: history.ready(grant))
        dispatch(B)
        with journal(root, readonly=True) as history:
            other = verify(history, B, run_id, 2, "confirmed")
            require(resume(history, A.session) == original)
            require(summary(history, project)["receipts"] == 0)
        retirement = f"retire-reviewed {project} 1 result"
        require(decide(retirement) == retirement)
        check()
        with journal(root) as history:
            history.retire(project, 1, "result")
            must_deny(lambda: history.ready(A))
        approval = f"start-new {project} {NEW.task_id} {NEW.correlation_id}"
        require(decide(approval) == approval)
        check()
        dispatch(NEW)
        with journal(root, readonly=True) as history:
            require(phase(history, A, 1) == "retired" and task_usage(history, A, run_id) is None)
            fresh = verify(history, NEW, run_id, 3, "confirmed", original[-1]["cursor"])
            require(resume(history, A.session) == original + fresh)
            require(verify(history, B, run_id, 2, "confirmed") == other)
            require(all(history.pending(g.session.project_id) is None for g in (A, B)))
        check()
    return dict(scope="temporary-local", github="read-only", owner_limit=1,
                decisions=["retire-unconfirmed", "authorize-fresh"], approval_mode="rehearsal",
                projects=[dict(alias="Aurora", plan=plans[0]), dict(alias="Beacon", plan=plans[1])],
                sequence=[dict(project=name, task=alias, events=len(rows), status=status,
                               fixture_receipt=covered)
                          for name, alias, rows, status, covered in (
                              ("Aurora", "first", original, "retired-unconfirmed", False),
                              ("Beacon", "first", other, "confirmed", True),
                              ("Aurora", "fresh", fresh, "confirmed", True))],
                prior_streams_unchanged=True, automatic_retries=0,
                measured_tokens=None, independent_handoff=False, accepted=False)


if __name__ == "__main__":
    if len(sys.argv) != 1 or not sys.stdin.isatty():
        sys.exit("Use an interactive terminal without arguments")
    try:
        with bound() as check:
            report = run(check, prompt)
        print(json.dumps(report, indent=2))
    except (EOFError, OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError,
            StopIteration, http.client.HTTPException, sqlite3.Error,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete integrated drill. No retry.")
