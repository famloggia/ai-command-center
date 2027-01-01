"""Interrupt only a disposable local relay and inspect it in a new interpreter."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from acc.adapter import Operation
from acc.codex_probe import CodexProbe, local_server
from acc.collector import resume
from acc.current_session import ROOT, bound, require
from acc.journal import digest, journal
from scripts.check_disconnect import check_backlog, dispatch_reviewed, must_deny, phase, prepare, prompt
from scripts.check_sessions import A, B, frames

INTERRUPTED = 73
EARLY_EXIT = 74
STOP_PROOF = b"worker-stopped\n"


def stop_before_result(grant, emit):
    """Cancel only the disposable slow marker. Never persist its terminal event."""
    terminal = []

    def observe(kind, detail):
        if kind == "end":
            terminal.append(detail)
        else:
            emit(kind, detail)

    with local_server() as wire:
        adapter = CodexProbe(wire, grant, slow=True, observe=observe)
        adapter.open(grant.session)
        start = adapter.start(Operation.EXECUTE, grant)
        require(start.attempt == grant and start.phase == "start" and start.simulated is False)
        stopped = adapter.cancel(grant)
        require(stopped.attempt == grant and stopped.phase == "fail" and stopped.simulated is False)
        require(type(adapter.exit_code) is int and adapter.exit_code != 0
                and terminal == [adapter.exit_code])
        adapter.close()
    # The worker is stopped and the local server reaped. The relay dies before
    # forwarding any terminal event or updating the durable dispatch phase.
    sys.stdout.buffer.write(STOP_PROOF)
    sys.stdout.buffer.flush()
    os._exit(EARLY_EXIT)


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


def interrupt(root, check, decide, *, early=False):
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

        if early:
            # Inject the fault in the reviewed new command only. The real route,
            # permissions, reservation, lock and event collector remain in force.
            with patch("acc.relay.execute", stop_before_result):
                channel(read, emit)
        else:
            channel(read, emit)
        raise RuntimeError("interruption point missed")

    with journal(root, readonly=True) as history:
        before = fingerprint(resume(history, A.session), resume(history, B.session))
    print(before, flush=True)
    dispatch_reviewed(root, check, decide, fresh, cut)
    raise RuntimeError("unexpected worker return")


def recover(root, *, early=False):
    pending = "dispatching" if early else "result"
    fresh = replace(A, task_id="task_new", correlation_id="corr_new")
    next_grant = replace(A, task_id="task_next", correlation_id="corr_next")
    with journal(root, readonly=True) as history:
        history.db.execute("BEGIN")
        require(history.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)])
        require(history.db.execute("SELECT COUNT(*) FROM markers").fetchone() == (3,))
        require([phase(history, grant, seq) for seq, grant in enumerate((A, B, fresh), 1)]
                == ["retired", "confirmed", pending])
        require(history.pending(A.session.project_id) == (3, pending))
        require(history.pending(B.session.project_id) is None)
        for grant in (A, B, fresh, next_grant):
            must_deny(lambda: history.ready(grant))
        rows = resume(history, A.session)
        other = resume(history, B.session)
        require(len(rows) == (9 if early else 11) and len(other) == 6)
        require(history.db.execute("SELECT COUNT(*) FROM marker_events_v1").fetchone()
                == (len(rows) + len(other),))
        original = rows[:6]
        tail = resume(history, A.session, original[-1]["cursor"])
        require(tail == rows[6:])
        events = [("orchestrator", "run_marker"), ("start", "marker"), ("stdout", "acc-ready")]
        if not early:
            events.extend([("end", "0"), ("developer", "marker_finished")])
        require([(row["kind"], row["detail"]) for row in tail] == events)
        require([row["position"] for row in tail] == list(range(1, len(events) + 1)))
        for key, label in (("task_id", "task_"), ("correlation_id", "corr_")):
            expected = label + digest(fresh.session.project_id, getattr(fresh, key)).hex()[:40]
            require(all(row[key] == expected for row in tail))
        return fingerprint(original, other)


def child(root, stage):
    with bound() as check:
        if stage in ("interrupt", "interrupt-early"):
            require(sys.stdin.isatty())
            check_backlog()
            interrupt(root, check, prompt, early=stage == "interrupt-early")
        require(stage in ("recover", "recover-early"))
        value = recover(root, early=stage == "recover-early")
        check()
        print(value, flush=True)


def launch(root, stage):
    return subprocess.run([sys.executable, "-I", "-B", "-c", BOOT, str(ROOT), str(root), stage],
                          cwd=ROOT, stdout=subprocess.PIPE, timeout=240)


def run(*, early=False):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        first = launch(root, "interrupt-early" if early else "interrupt")
        require(first.returncode == (EARLY_EXIT if early else INTERRUPTED))
        before, proof = first.stdout[:65], first.stdout[65:]
        require(len(before) == 65 and proof == (STOP_PROOF if early else b""))
        second = launch(root, "recover-early" if early else "recover")
        require(second.returncode == 0 and second.stdout == before)
    report = dict(scope="temporary-local", process_restart=True, original="retired-unconfirmed",
                  interrupted="result-review-required", other="confirmed",
                  prior_streams_unchanged=True, replay_blocked=True, replacement_blocked=True,
                  automatic_retries=0, accepted=False)
    if early:
        report.update(interrupted="dispatching-review-required", terminal_recorded=False,
                      recovered_outcome="unknown", worker_stop_verified=True)
    return report


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--before-result"]) or not sys.stdin.isatty():
        sys.exit("Use an interactive terminal with optional --before-result")
    try:
        print(json.dumps(run(early=bool(sys.argv[1:])), indent=2))
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete restart drill. No retry.")
