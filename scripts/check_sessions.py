"""Two synthetic channels, one existing developer and disposable local state."""
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from acc.bridge import DEMO
from acc.collector import resume
from acc.current_session import bound, require
from acc.journal import journal
from acc.sessions import connect


def project(name):
    return replace(DEMO, session=replace(DEMO.session, project_id="project_" + name,
                                         session_id="session_" + name))


A = project("aurora")
B = project("beacon")


def frames(order, receipt):
    for grant, action in ((order, "run_marker"), (receipt, "acknowledged")):
        yield dict(project=grant.session.project_id, task=grant.task_id,
                   correlation=grant.correlation_id, action=action)


def deliver(channel, grant):
    messages = []
    channel(frames(grant, grant).__next__, messages.append)
    require(len(messages) == 2 and all(grant.session.project_id in m for m in messages))


def pilot(root, check):
    with journal(root) as first:
        stale = connect(first, A, check)
        beacon = connect(first, B, check)
        with journal(root) as restarted:
            aurora = connect(restarted, A, check)
            try:
                stale(lambda: None, lambda _: require(False))
            except PermissionError:
                pass
            else:
                raise RuntimeError("stale route accepted")
            deliver(beacon, B)
            deliver(aurora, A)
            prefix = resume(restarted, A.session, limit=3)
            require(len(prefix) == 3)
    with journal(root) as reopened:
        cursor = prefix[-1]["cursor"]
        left = prefix + resume(reopened, A.session, cursor)
        right = resume(reopened, B.session)
        for rows in (left, right):
            require([(r["kind"], r["detail"]) for r in rows] == [
                ("orchestrator", "run_marker"), ("start", "marker"), ("stdout", "acc-ready"),
                ("end", "0"), ("developer", "marker_finished"), ("orchestrator", "acknowledged")])
        for key in ("task_id", "correlation_id", "cursor"):
            require(set(r[key] for r in left).isdisjoint(r[key] for r in right))
        try:
            resume(reopened, B.session, cursor)
        except ValueError:
            pass
        else:
            raise RuntimeError("foreign cursor accepted")
        for grant in (A, B):
            try:
                connect(reopened, grant, check)
            except PermissionError:
                continue
            raise RuntimeError("replay accepted")
        return [len(left), len(right)]


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        with bound() as check, tempfile.TemporaryDirectory() as root:
            pilot(Path(root), check)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError, StopIteration,
            sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete session pilot. No retry.")
    print("PASS two isolated local markers, six events each, restart, stale route, cursor and replay checks")
