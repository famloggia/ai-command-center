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


def run(check):
    plans = [plan(A.session.project_id, False), plan(B.session.project_id, True)]
    check_backlog()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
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
    return dict(scope="synthetic-local", plans=plans, github="read-only",
                first="unconfirmed-review-required", second="confirmed",
                replay_blocked=True, replacement_blocked=True,
                measured_tokens=None, independent_handoff=False, accepted=False)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        with bound() as recheck:
            result = run(recheck)
        print(json.dumps(result, indent=2))
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError, StopIteration,
            http.client.HTTPException, sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete disconnect drill. No retry.")
