"""Interrupt only a disposable local relay and inspect it in a new interpreter."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from acc.collector import resume
from acc.current_session import ROOT, bound, require
from acc.journal import digest, journal
from scripts.check_disconnect import check_backlog, dispatch_reviewed, must_deny, phase, prepare, prompt
from scripts.check_sessions import A, B, frames

INTERRUPTED = 73
BOOT = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from scripts.check_restart import child
try:
    child(Path(sys.argv[2]), sys.argv[3])
except (Exception, KeyboardInterrupt):
    sys.exit("STOP incomplete child stage")
"""


def fingerprint(original, other):
    data = json.dumps([original, other], sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def interrupt(root, check, decide):
    fresh, _ = prepare(root, check)

    def cut(channel, grant):
        order = next(frames(grant, grant))
        sent = 0

        def emit(_):
            nonlocal sent
            sent += 1

        def read():
            if sent == 1:
                return order
            require(sent == 2)
            # The relay has already stored the result. No exception handler or
            # context manager gets an opportunity to finalize this delivery.
            os._exit(INTERRUPTED)

        channel(read, emit)
        raise RuntimeError("interruption point missed")

    with journal(root, readonly=True) as history:
        before = fingerprint(resume(history, A.session), resume(history, B.session))
    print(before, flush=True)
    dispatch_reviewed(root, check, decide, fresh, cut)
    raise RuntimeError("unexpected worker return")


def recover(root):
    fresh = replace(A, task_id="task_new", correlation_id="corr_new")
    next_grant = replace(A, task_id="task_next", correlation_id="corr_next")
    with journal(root, readonly=True) as history:
        history.db.execute("BEGIN")
        require(history.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
        require(history.db.execute("SELECT COUNT(*) FROM markers").fetchone() == (3,))
        require([phase(history, grant, seq) for seq, grant in enumerate((A, B, fresh), 1)]
                == ["retired", "confirmed", "result"])
        require(history.pending(A.session.project_id) == (3, "result"))
        require(history.pending(B.session.project_id) is None)
        for grant in (A, B, fresh, next_grant):
            must_deny(lambda: history.ready(grant))
        rows = resume(history, A.session)
        other = resume(history, B.session)
        require(len(rows) == 11 and len(other) == 6)
        original = rows[:6]
        tail = resume(history, A.session, original[-1]["cursor"])
        require(tail == rows[6:])
        require([(row["kind"], row["detail"]) for row in tail] == [
            ("orchestrator", "run_marker"), ("start", "marker"), ("stdout", "acc-ready"),
            ("end", "0"), ("developer", "marker_finished")])
        for key, label in (("task_id", "task_"), ("correlation_id", "corr_")):
            expected = label + digest(fresh.session.project_id, getattr(fresh, key)).hex()[:40]
            require(all(row[key] == expected for row in tail))
        return fingerprint(original, other)


def child(root, stage):
    with bound() as check:
        if stage == "interrupt":
            require(sys.stdin.isatty())
            check_backlog()
            interrupt(root, check, prompt)
        require(stage == "recover")
        value = recover(root)
        check()
        print(value, flush=True)


def launch(root, stage):
    return subprocess.run([sys.executable, "-I", "-B", "-c", BOOT, str(ROOT), str(root), stage],
                          cwd=ROOT, stdout=subprocess.PIPE, timeout=240)


def run():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        first = launch(root, "interrupt")
        require(first.returncode == INTERRUPTED and len(first.stdout) == 65)
        second = launch(root, "recover")
        require(second.returncode == 0 and second.stdout == first.stdout)
    return dict(scope="temporary-local", process_restart=True, original="retired-unconfirmed",
                interrupted="result-review-required", other="confirmed",
                prior_streams_unchanged=True, replay_blocked=True, replacement_blocked=True,
                automatic_retries=0, accepted=False)


if __name__ == "__main__":
    if len(sys.argv) != 1 or not sys.stdin.isatty():
        sys.exit("Use an interactive terminal without arguments")
    try:
        print(json.dumps(run(), indent=2))
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete restart drill. No retry.")
