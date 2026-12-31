"""One-project offline dispatch simulation with a replayable private journal."""
import argparse
import json
import re
import sqlite3
import sys
import uuid
from contextlib import closing
from dataclasses import replace
from graphlib import TopologicalSorter
from pathlib import Path

from acc.adapter import Attempt, Session
from acc.evidence import revision
from acc.progress import STATES
from acc.recovery import assess, validate
from acc.scheduler import Queue, fields
from acc.sizing import count
from acc.team import from_dict
from contracts.v1 import require, unique_fields

ROLES = {"develop": "developer", "test": "qa", "review": "reviewer"}


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_fields)


class Router:
    def __init__(self, plan, run):
        self.guarded = type(plan) is dict and "recovery" in plan
        fields(plan, "team project_id limits tasks grants" + (" recovery" if self.guarded else ""))
        require(not self.guarded or plan["recovery"] is True, "invalid recovery mode")
        self.last_tick = 0
        self.condition = "active"
        self.team = from_dict(plan["team"])
        require(plan["project_id"] == self.team.project_id, "project mismatch")
        self.queue = Queue(plan["limits"])
        require(self.queue.limit == 1 and len(self.queue.limits) == 1, "one local slot required")
        self.run = run
        self.tasks, self.routes, self.accepted = {}, {}, {}
        self.active = None
        self.finished = {}
        graph = TopologicalSorter()
        require(type(plan["tasks"]) is list and plan["tasks"], "empty plan")
        for task in plan["tasks"]:
            fields(task, "issue depends operation priority cpu mib state closed accepted_revision")
            n, deps = task["issue"], task["depends"]
            require(count(n, 1) and n < 2**53 and n not in self.tasks and task["operation"] in ROLES,
                    "invalid issue")
            require(type(deps) is list and all(count(d, 1) for d in deps)
                    and len(deps) == len(set(deps)), "invalid dependencies")
            require(count(task["priority"]) and task["priority"] <= 3 and
                    count(task["cpu"], 1) and count(task["mib"], 1), "invalid demand")
            state, closed, sha = task["state"], task["closed"], task["accepted_revision"]
            require(state in STATES and type(closed) is bool and closed == (state == "DONE"),
                    "inconsistent workflow")
            if closed:
                require(revision(sha), "missing acceptance")
                self.accepted[n] = sha
            else:
                require(sha is None, "unexpected acceptance")
            self.tasks[n] = task
            graph.add(n, *deps)
        require(all(d in self.tasks for t in self.tasks.values() for d in t["depends"]), "missing dependency")
        graph.prepare()
        require(all(d in self.accepted for n in self.accepted for d in self.tasks[n]["depends"]),
                "inconsistent acceptance")
        require(type(plan["grants"]) is list, "invalid grants")
        for grant in plan["grants"]:
            fields(grant, "issue slot capabilities")
            n, slot, caps = grant["issue"], grant["slot"], grant["capabilities"]
            require(count(n, 1) and n in self.tasks and n not in self.routes and
                    count(slot, 1) and slot <= len(self.team.members), "ambiguous grant")
            require(type(caps) is list and all(c in ROLES for c in caps)
                    and len(set(caps)) == len(caps), "invalid capabilities")
            self.routes[n] = (slot, caps)

    def state(self, n):
        if n in self.accepted:
            return "DONE"
        if n in self.finished:
            return "VERIFY"
        if n in self.queue.closed:
            return "failed"
        if n in self.queue.running:
            return self.condition
        if n in self.queue.waiting:
            return "queued"
        task = self.tasks[n]
        if task["state"] != "TODO":
            return "workflow_hold"
        if not all(d in self.accepted for d in task["depends"]):
            return "dependencies"
        if n not in self.routes:
            return "unauthorized"
        slot, caps = self.routes[n]
        member = self.team.members[slot - 1]
        op = task["operation"]
        if member.subagent or member.role != ROLES[op] or op not in caps:
            return "unsupported"
        if not self.queue.limits[0] or task["cpu"] > self.queue.cpu or task["mib"] > self.queue.mib:
            return "ineligible"
        return "ready"

    def dispatch(self, seq):
        if self.active and self.condition in ("hold", "manual"):
            return dict(result=self.condition)
        for n in sorted(self.tasks, key=lambda i: self.tasks[i]["priority"]):
            if self.state(n) == "ready":
                task = self.tasks[n]
                self.queue.submit(dict(action="submit", job=n, project=1, priority=task["priority"],
                                       cpu=task["cpu"], mib=task["mib"]))
        result, starts = self.queue.dispatch()
        if not starts:
            return dict(result=result if self.queue.waiting else "idle")
        start, = starts
        return self.assign(start["job"], seq)

    def assign(self, n, seq):
        self.condition = "active"
        slot = self.routes[n][0]
        member = self.team.members[slot - 1]
        correlation = self.run + str(seq)
        session = Session(self.team.project_id, member.agent_id, "session_" + correlation)
        self.team.member_for(session)
        self.active = Attempt(session, f"issue_{n}", f"task_{n}", "corr_" + correlation)
        return dict(result="assigned", issue=n, slot=slot, attempt=self.queue.running[n].attempt,
                    correlation=self.active.correlation_id)

    def recover(self, event):
        validate(event)
        n = event["issue"]
        job = self.queue.running.get(n)
        if not job or event["slot"] != self.routes[n][0] or event["correlation"] != self.active.correlation_id:
            return dict(result="stale")
        if self.condition == "manual":
            return dict(result="manual", reason="owner_required")
        report = assess(event, self.team.project_id, job, self.last_tick, self.queue.pressure)
        result = report["result"]
        self.last_tick = max(self.last_tick, event["now"])
        if result == "retry":
            # Keep the same reservation. A queued sibling cannot consume this retry.
            self.queue.running[n] = replace(job, attempt=job.attempt + 1)
            report["assignment"] = self.assign(n, event["seq"])
        elif result == "verify":
            self.queue.step(dict(action="finish", job=n, attempt=job.attempt))
            self.finished[n] = (self.active.correlation_id, event["source"]["revision"])
            self.active = None
        else:
            self.condition = result
        return report

    def step(self, event):
        action = event["action"]
        if action == "dispatch":
            fields(event, "seq action")
            return self.dispatch(event["seq"])
        if action == "pressure":
            fields(event, "seq action enabled")
            return dict(result=self.queue.step(dict(action=action, enabled=event["enabled"]))["result"])
        if self.guarded and action == "reconcile":
            return self.recover(event)
        require(not self.guarded or action == "accept", "reconciliation required")
        require(action in ("finish", "fail", "accept"), "unknown action")
        fields(event, "seq action issue slot correlation" + ("" if action == "fail" else " revision"))
        n, slot, corr = event["issue"], event["slot"], event["correlation"]
        require(count(n, 1) and n in self.tasks and count(slot, 1) and type(corr) is str
                and re.fullmatch("corr_[a-z0-9]{1,48}", corr), "invalid response")
        if action != "fail":
            require(revision(event["revision"]), "invalid revision")
        if n not in self.routes or slot != self.routes[n][0]:
            return dict(result="stale")
        if action == "accept":
            if n in self.accepted or self.finished.get(n) != (corr, event["revision"]):
                return dict(result="stale")
            self.accepted[n] = event["revision"]
            return dict(result="accepted")
        job = self.queue.running.get(n)
        if not job or not self.active or self.active.correlation_id != corr:
            return dict(result="stale")
        result = self.queue.step(dict(action=action, job=n, attempt=job.attempt))
        self.active = None
        if action == "finish":
            self.finished[n] = (corr, event["revision"])
        return dict(result=result["result"])


def apply(db, raw, *, create=False):
    """Serialize writers. A repeated event returns no new assignment."""
    data = parse(raw)
    fields(data, "plan events" if create else "events")
    require(type(data["events"]) is list, "invalid log")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if create:
            db.execute("CREATE TABLE scenario (run TEXT PRIMARY KEY, plan TEXT NOT NULL, last_seq INTEGER NOT NULL)")
            db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, body TEXT, receipt TEXT)")
            db.execute("INSERT INTO scenario VALUES (?,?,0)", (uuid.uuid4().hex, json.dumps(data["plan"])))
        (run, plan, last_seq), = db.execute("SELECT run, plan, last_seq FROM scenario")
        router = Router(parse(plan), run)
        previous = {}
        for seq, body, receipt in db.execute("SELECT seq, body, receipt FROM events ORDER BY seq"):
            event = parse(body)
            require(seq == len(previous) + 1 and event["seq"] == seq
                    and router.step(event) == parse(receipt), "inconsistent log")
            previous[seq] = body
        require(last_seq == len(previous), "incomplete log")
        results = []
        for event in data["events"]:
            require(type(event) is dict and count(event["seq"], 1) and event["seq"] < 10**15, "invalid sequence")
            seq = event["seq"]
            body = json.dumps(event, sort_keys=True)
            if seq in previous:
                require(previous[seq] == body, "changed event")
                results.append(dict(seq=seq, result="duplicate"))
                continue
            require(seq == len(previous) + 1, "sequence gap")
            result = router.step(event)
            db.execute("INSERT INTO events VALUES (?,?,?)", (seq, body, json.dumps(result)))
            previous[seq] = body
            results.append(dict(seq=seq, **result))
        if len(previous) != last_seq:
            db.execute("UPDATE scenario SET last_seq=?", (len(previous),))
        active = router.active
        pending = None
        if active:
            n, = router.queue.running
            pending = dict(issue=n, slot=router.routes[n][0], correlation=active.correlation_id)
        return dict(mode="simulation", activation_authorized=False, next_seq=len(previous) + 1,
                    results=results, pending=pending, states={n: router.state(n) for n in router.tasks},
                    verification=[dict(issue=n, slot=router.routes[n][0], correlation=c, revision=r)
                                  for n, (c, r) in router.finished.items() if n not in router.accepted])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--new")
    mode.add_argument("--resume")
    args = parser.parse_args()
    name = args.new if args.new is not None else args.resume
    require(re.fullmatch("[a-z][a-z0-9-]{0,40}", name), "invalid name")
    root = Path(__file__).resolve().parents[1] / ".acc"
    folder = root / ("dispatch-" + name)
    path = folder / "history.sqlite"
    require(not root.is_symlink() and not folder.is_symlink() and not path.is_symlink(), "invalid path")
    if args.new:
        root.mkdir(exist_ok=True)
        folder.mkdir(mode=0o700)
        path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db:
        print(json.dumps(apply(db, sys.stdin.buffer.read(), create=bool(args.new)), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError, OSError, sqlite3.Error):
        sys.exit("STOP check the private scenario, journal and event sequence.")
