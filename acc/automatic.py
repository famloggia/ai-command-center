"""One subscription-backed synthetic exchange. No arbitrary input."""
import secrets
import subprocess
import sys
from dataclasses import replace

from acc.bridge import DEMO
from acc.current_session import bound
from acc.journal import journal
from acc.permissions import MarkerPermissions
from acc.relay import exchange
from acc.receipt_check import compare
from acc.subscription import endpoint
from acc.sessions import connect
from acc.usage import FIELDS, bind, counts, record, task_usage


def run(client, recheck, report, history):
    grant = replace(DEMO, task_id="task_" + secrets.token_hex(6),
                    correlation_id="corr_" + secrets.token_hex(12))
    permissions = MarkerPermissions([(grant, recheck)])

    def deliver(read, emit):
        exchange(grant, recheck, permissions, history, read, emit)

    return _run(client, report, history, grant, "run_" + secrets.token_hex(12), deliver)


def run_project(client, recheck, report, history, grant, run_id):
    """Trusted setup supplies the ticket and run. No CLI or prompt routing."""
    deliver = connect(history, grant, recheck)
    return _run(client, report, history, grant, run_id, deliver)


def _run(client, report, history, grant, run_id, deliver):
    thread = client.thread
    responses = []

    def send(prompt):
        if not responses:
            bind(history, grant, run_id, thread)
        if client.thread != thread:
            raise PermissionError("thread changed")
        if responses:
            report("Marker exit 0 verified. Requesting receipt.")
        else:
            report("Requesting synthetic order.")
        responses.append(client.ask(prompt))
        if client.thread != thread:
            raise PermissionError("thread changed")

    deliver(lambda: responses[-1], send)
    if not record(history, grant.session, thread, client.usage, grant=grant, run_id=run_id):
        raise ValueError("expected a fresh receipt")
    if task_usage(history, grant, run_id) != dict(zip(FIELDS, counts(client.usage))):
        raise ValueError("task receipt mismatch")
    report(compare(history, grant.session, thread, client.usage))
    report("PASS matched order, command result and receipt")
    return grant


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "--demo":
        sys.exit("Use --demo for one included-usage test.")
    with bound() as recheck, journal() as history, endpoint(recheck) as client:
        run(client, recheck, lambda message: print(message, flush=True), history)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete exchange. No retry. Run python3 -m scripts.review_marker status.")
