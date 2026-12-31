"""Check the real local marker with synthetic messages and disposable history."""
import subprocess
import sys
import tempfile
from pathlib import Path

from acc.bridge import DEMO
from acc.collector import resume
from acc.current_session import bound, require
from acc.journal import journal
from acc.permissions import MarkerPermissions
from acc.relay import exchange


def main():
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    scope = dict(project=DEMO.session.project_id, task=DEMO.task_id, correlation=DEMO.correlation_id)
    replies = iter([dict(scope, action="run_marker"), dict(scope, action="acknowledged")])
    with bound() as check, tempfile.TemporaryDirectory() as root:
        with journal(Path(root)) as history:
            exchange(DEMO, check, MarkerPermissions([(DEMO, check)]), history,
                     replies.__next__, lambda _: None)
            page = resume(history, DEMO.session, limit=3)
            require(len(page) == 3)
        with journal(Path(root)) as history:
            rows = page + resume(history, DEMO.session, page[-1]["cursor"])
            require([(r["kind"], r["detail"]) for r in rows] == [
                ("orchestrator", "run_marker"), ("start", "marker"), ("stdout", "acc-ready"),
                ("end", "0"), ("developer", "marker_finished"), ("orchestrator", "acknowledged")])
            require(len({r["task_id"] for r in rows}) == 1)
            stream = history.collector(DEMO)
            for row in rows:
                detail = int(row["detail"]) if row["kind"] == "end" else row["detail"]
                require(not stream.append(row["position"], row["kind"], detail))
            require(resume(history, DEMO.session) == rows)
    print("PASS six events, one task, exit 0, reconnect and replay without duplicates")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError,
            StopIteration, subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP collector trial incomplete. No retry.")
