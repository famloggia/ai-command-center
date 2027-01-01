"""Read-only pilot preflight. There is deliberately no live command."""
import http.client
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
from dataclasses import replace

from acc.automatic import run_project
from acc.collector import resume
from acc.current_session import ROOT, bound, require
from acc.journal import journal
from acc.subscription import endpoint
from acc.usage import FIELDS, summary, task_usage
from scripts import pilot_consent
from scripts.check_disconnect import check_backlog, phase
from scripts.check_integrated import ORDER, sizing
from scripts.check_sessions import A, B


def revision():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, timeout=5,
                                       stderr=subprocess.DEVNULL, text=True).strip()

    head = git("rev-parse", "HEAD")
    require(re.fullmatch("[0-9a-f]{40}", head) and not git("status", "--porcelain"))
    return head


def inspect(check):
    head = revision()
    check()
    check_backlog()
    plans = [sizing([grant]) for grant in (A, B)]
    check()
    require(revision() == head)
    return dict(revision=head, github="read-only", developer_limit=1,
                plans=plans, projects=["Aurora", "Beacon"], turns_per_project=2,
                max_turns=4, retries=0, paid_fallback=False, live_enabled=False,
                model_turns_started=0, accepted=False)


def verify(root, grant, run_id, number, expected):
    with journal(root, readonly=True) as history:
        require(phase(history, grant, number) == "confirmed")
        rows = resume(history, grant.session)
        require([(row["kind"], row["detail"]) for row in rows] ==
                ORDER + [("orchestrator", "acknowledged")])
        _, task, corr = history.keys(grant)
        for pos, row in enumerate(rows, 1):
            require(row["position"] == pos and row["task_id"] == "task_" + task.hex()[:40]
                    and row["correlation_id"] == "corr_" + corr.hex()[:40])
        detail = task_usage(history, grant, run_id)
        require(detail is not None and detail == expected)
        require(all(detail[key] is not None for key in FIELDS[:2]))
        totals = summary(history, grant.session.project_id)
        require(totals["receipts"] == 1 and
                all(totals["metrics"][key]["total"] == detail[key] for key in FIELDS))
        return rows


def rehearse(check, approval, workspace, open_fixture):
    """Test seam only. Trusted test code supplies the decision and transport."""
    if open_fixture is endpoint:
        raise PermissionError("fixture transport required")
    plan = inspect(check)
    head = plan["revision"]
    # Commit outside the disposable workspace before any endpoint can open.
    pilot_consent.consume(head, approval)
    coverage = _exchange(check, head, workspace, open_fixture)
    return dict(scope="offline-fixture", projects=len(coverage), receipts=len(coverage),
                measured_tokens=None, accepted=False)


def _exchange(check, head, workspace, open_client):
    """Internal shared route. Call only after consuming the appropriate decision."""
    root = workspace / "pilot"
    root.mkdir(mode=0o700, exist_ok=False)
    run_id = "run_" + secrets.token_hex(12)
    threads = set()
    completed = []

    def authorize(account=None):
        require(revision() == head)
        if account is None:
            check()
        else:
            check(account)

    for number, template in enumerate((A, B), 1):
        grant = replace(template, issue_id="issue_47", task_id="task_" + secrets.token_hex(6),
                        correlation_id="corr_" + secrets.token_hex(12))
        authorize()
        with journal(root) as history, open_client(authorize) as client:
            require(client.calls == 0 and not client.failed and client.thread not in threads
                    and client.thread != os.getenv("CODEX_THREAD_ID"))
            threads.add(client.thread)
            run_project(client, authorize, lambda _: None, history, grant, run_id)
            require(client.calls == 2 and not client.failed)
            expected = {key: client.usage.get(key) for key in FIELDS}
        rows = verify(root, grant, run_id, number, expected)
        completed.append((grant, expected, rows))
    authorize()
    for number, (grant, expected, rows) in enumerate(completed, 1):
        require(verify(root, grant, run_id, number, expected) == rows)
    return [dict(turns=2, events=len(rows), confirmed=True,
                 measured_fields=[key for key in FIELDS if expected[key] is not None])
            for _, expected, rows in completed]


def main():
    if sys.argv[1:]:
        sys.exit("No arguments accepted")
    with bound() as check:
        result = inspect(check)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError,
            http.client.HTTPException, sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete preflight. No live pilot authorized.")
