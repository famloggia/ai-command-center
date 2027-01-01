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
from acc.usage import record


def run(client, recheck, report, history):
    grant = replace(DEMO, task_id="task_" + secrets.token_hex(6),
                    correlation_id="corr_" + secrets.token_hex(12))
    responses = []

    def send(prompt):
        if responses:
            report("Marker exit 0 verified. Requesting receipt.")
        else:
            report("Requesting synthetic order.")
        responses.append(client.ask(prompt))

    exchange(grant, recheck, MarkerPermissions([(grant, recheck)]), history,
             lambda: responses[-1], send)
    if not record(history, grant.session, client.thread, client.usage):
        raise ValueError("expected a fresh receipt")
    report(compare(history, grant.session, client.thread, client.usage))
    report("PASS matched order, command result and receipt")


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
