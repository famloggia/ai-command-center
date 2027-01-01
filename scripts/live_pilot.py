"""Explicit owner-only pilot. No default dispatch, retries or caller-supplied transport."""
import http.client
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

from acc.current_session import ROOT, bound, require
from acc.journal import journal
from acc.subscription import endpoint
from scripts import check_preflight as pilot
from scripts import pilot_consent, check_macos


def _main_revision(head):
    require(pilot.revision() == head)
    for args, expected in ((("symbolic-ref", "HEAD"), "refs/heads/main"),
                           (("rev-parse", "refs/remotes/origin/main"), head)):
        actual = subprocess.check_output(["git", *args], cwd=ROOT, timeout=5,
                                         stderr=subprocess.DEVNULL, text=True)
        require(actual.strip() == expected)


def _confirm(reason):
    try:
        check_macos.check_native(reason)
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("STOP macOS " + check_macos.failure(exc), file=sys.stderr, flush=True)
        raise


def _stage(name):
    print("ACC-047 " + name, file=sys.stderr, flush=True)


def _launch(head, progress=_stage):
    progress("developer-binding")
    with bound() as check:
        progress("main-revision")
        _main_revision(head)
        progress("preflight")
        plan = pilot.inspect(check)
        require(plan["revision"] == head)
        reason = pilot_consent.live_reason(head)
        progress("macOS-confirmation (90s)")
        _confirm(reason)
        progress("post-confirmation-checks")
        _main_revision(head)
        check()
        # Claim under the developer lock and commit before creating a workspace.
        progress("single-use-record")
        with journal() as history:
            pilot_consent.claim_live(history, head, reason)
            progress("private-workspace")
            location = history.db.execute("PRAGMA database_list").fetchone()[2]
            workspace = Path(location).parent / ("pilot-" + head)
            workspace.mkdir(mode=0o700, exist_ok=False)
        progress("project-exchange")
        coverage = pilot._exchange(check, head, workspace, endpoint)
        progress("verified-receipts")
        return dict(scope="subscription-pilot", revision=head, github=plan["github"],
                    projects=plan["projects"], plans=plan["plans"], coverage=coverage,
                    receipt_count=len(coverage), retries=0, accepted=False)


def main():
    if (len(sys.argv) != 3 or sys.argv[1] != "--live"
            or not re.fullmatch("[0-9a-f]{40}", sys.argv[2]) or not sys.stdin.isatty()):
        sys.exit("STOP explicit interactive live decision required")
    print(json.dumps(_launch(sys.argv[2]), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError,
            http.client.HTTPException, sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP pilot incomplete. Preserve local evidence and review. No retry.")
