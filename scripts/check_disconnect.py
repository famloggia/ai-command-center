"""Lost acknowledgment drill. One developer, two disposable marker routes."""
import http.client
import json
import socket
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from acc.collector import resume
from acc.current_session import ROOT, bound, project_directory, require
from acc.github import CURRENT
from acc.github_sync import Sync
from acc.journal import journal
from acc.sessions import connect
from scripts.check_pilot import plan
from scripts.check_sessions import A, B, deliver, frames


def mapping():
    project_directory(ROOT)
    return CURRENT


def check_backlog():
    snapshot = Sync(mapping(), recheck=mapping).read()
    expected = {46: "closed", 47: "open", 77: "closed"}
    states = [item for item in snapshot.issues.values() if item["number"] in expected]
    require(len(states) == len(expected) and
            {i["number"]: i["state"] for i in states} == expected)


class MissingAck(ConnectionError):
    pass


def lose_ack(channel):
    # The synthetic peer closes its sending side after receiving the result.
    local, peer = socket.socketpair()
    with local, peer:
        local.settimeout(3)
        peer.settimeout(3)
        prompts = 0

        def send(message):
            nonlocal prompts
            prompts += 1
            payload = message.encode()
            local.sendall(payload)
            require(remote.read(len(payload)) == payload)
            if prompts == 1:
                peer.sendall(json.dumps(next(frames(A, A))).encode() + b"\n")
            elif prompts == 2:
                peer.shutdown(socket.SHUT_WR)
            else:
                raise RuntimeError("unexpected resend")

        with local.makefile("rb") as stream, peer.makefile("rb") as remote:
            def read():
                line = stream.readline(1025)
                if not line:
                    raise MissingAck
                return json.loads(line)

            try:
                channel(read, send)
            except MissingAck:
                require(prompts == 2)
                return
            raise RuntimeError("missing acknowledgment accepted")


def must_deny(operation):
    try:
        operation()
    except PermissionError:
        return
    raise RuntimeError("unexpected permission")


def phase(history, grant, seq):
    row = history.db.execute(
        "SELECT phase FROM markers WHERE seq=? AND project=? AND task=? AND correlation=?",
        (seq, *history.keys(grant))).fetchone()
    require(row is not None)
    return row[0]


def dispatch_reviewed(root, check, decide, fresh, dispatch):
    project = A.session.project_id
    with journal(root, readonly=True) as history:
        original = resume(history, A.session)
        other = resume(history, B.session)
        require(history.pending(project) == (1, "result") and phase(history, A, 1) == "result")
    retirement = f"retire-reviewed {project} 1 result"
    require(decide(retirement) == retirement)
    check()
    with journal(root) as history:
        require(phase(history, A, 1) == "result")
        history.retire(project, 1, "result")
    # Retiring an unresolved ticket does not authorize another command.
    with journal(root) as history:
        require(phase(history, A, 1) == "retired" and history.pending(project) is None)
        must_deny(lambda: history.retire(project, 1, "result"))
        for old in (A, replace(A, task_id=fresh.task_id),
                    replace(A, correlation_id=fresh.correlation_id)):
            must_deny(lambda: history.ready(old))
    approval = f"start-new {project} {fresh.task_id} {fresh.correlation_id}"
    require(decide(approval) == approval)
    check()
    with journal(root) as history:
        require(phase(history, A, 1) == "retired" and phase(history, B, 2) == "confirmed")
        require(resume(history, A.session) == original and resume(history, B.session) == other)
        dispatch(connect(history, fresh, check), fresh)
    return original, other


def resume_reviewed(root, check, decide, fresh, prefix):
    original, other = dispatch_reviewed(root, check, decide, fresh, deliver)
    with journal(root, readonly=True) as history:
        require([phase(history, grant, seq) for seq, grant in enumerate((A, B, fresh), 1)]
                == ["retired", "confirmed", "confirmed"])
        require(resume(history, B.session) == other)
        tail = resume(history, A.session, original[-1]["cursor"])
        require(resume(history, A.session) == original + tail)
        require([(row["kind"], row["detail"]) for row in tail] ==
                prefix + [("orchestrator", "acknowledged")])
        for key in ("task_id", "correlation_id"):
            require(len({row[key] for row in tail}) == 1 and tail[0][key] != original[0][key])
        for grant in (A, B, fresh):
            must_deny(lambda: history.ready(grant))
    return dict(original="retired-unconfirmed", next_task="confirmed",
                prior_events_preserved=True, other_project_unchanged=True,
                stale_review_blocked=True, partial_reuse_blocked=True)


def prompt(expected):
    if expected.startswith("retire-reviewed "):
        print("Drill only. Aurora exited 0 without acknowledgment. Beacon confirmed. "
              "Retire the old ticket without confirming or retrying it?", file=sys.stderr)
    else:
        print("Drill only. Old ticket retired. Run one fresh local marker?", file=sys.stderr)
    print("Type exactly to proceed or press Enter to stop: " + expected, file=sys.stderr, flush=True)
    return input()


def prepare(root, check):
    with journal(root) as history:
        lose_ack(connect(history, A, check))
    fresh = replace(A, task_id="task_new", correlation_id="corr_new")
    project = A.session.project_id
    with journal(root) as history:
        require(history.pending(project) == (1, "result"))
        for grant in (A, fresh):
            must_deny(lambda: connect(history, grant, check))
        deliver(connect(history, B, check), B)
    with journal(root, readonly=True) as history:
        require(history.pending(project) == (1, "result"))
        require(history.db.execute("SELECT phase FROM markers ORDER BY seq").fetchall()
                == [("result",), ("confirmed",)])
        prefix = [("orchestrator", "run_marker"), ("start", "marker"),
                  ("stdout", "acc-ready"), ("end", "0"), ("developer", "marker_finished")]
        for grant, last in ((A, ("error", "disconnected")), (B, ("orchestrator", "acknowledged"))):
            rows = resume(history, grant.session)
            require([(row["kind"], row["detail"]) for row in rows] == prefix + [last])
    check()
    return fresh, prefix


def run(check, decide=None):
    plans = [plan(A.session.project_id, False), plan(B.session.project_id, True)]
    check_backlog()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        fresh, prefix = prepare(root, check)
        review = None
        if decide is not None:
            review = resume_reviewed(root, check, decide, fresh, prefix)
            check()
    result = dict(scope="synthetic-local", plans=plans, github="read-only",
                  first="unconfirmed-review-required", second="confirmed",
                  replay_blocked=True, replacement_blocked=True,
                  measured_tokens=None, independent_handoff=False, accepted=False)
    if review is not None:
        result.update(first="retired-unconfirmed", review=review)
    return result


if __name__ == "__main__":
    interactive = sys.argv[1:] == ["--resume"]
    if sys.argv[1:] and not (interactive and sys.stdin.isatty()):
        sys.exit("Use no arguments or --resume from an interactive terminal")
    try:
        with bound() as recheck:
            result = run(recheck, prompt if interactive else None)
        print(json.dumps(result, indent=2))
    except (EOFError, OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError, StopIteration,
            http.client.HTTPException, sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete disconnect drill. No retry.")
