"""Rehearse operator review against disposable history and a fixed local marker."""
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

from acc.bridge import Bridge, DEMO, execute
from acc.current_session import bound, require
from acc.journal import journal
from acc.permissions import MarkerPermissions
from acc.relay import exchange
from scripts.review_marker import review


def drill(phase, recheck, decision, worker=execute):
    require(phase in ("dispatching", "result"))
    project = DEMO.session.project_id
    fresh = replace(DEMO, task_id="task_next", correlation_id="corr_next")
    completed = []

    def dispatch(grant):
        require(not completed)
        event, code = worker(grant)
        require(event.attempt == grant and event.phase == "finish" and event.simulated is False
                and type(code) is int and code == 0)
        completed.append(True)
        if phase == "dispatching":
            raise BrokenPipeError
        return event, code

    order = dict(project=project, task=DEMO.task_id, correlation=DEMO.correlation_id,
                 action="run_marker")

    def read():
        if completed:
            raise TimeoutError
        return order

    with tempfile.TemporaryDirectory() as directory:
        home = Path(directory)
        with journal(home) as history:
            try:
                exchange(DEMO, recheck, MarkerPermissions([(DEMO, recheck)]), history,
                         read, lambda _: None, lambda grant: Bridge(grant, dispatch))
            except (TimeoutError, RuntimeError) as error:
                if phase == "result":
                    require(isinstance(error, TimeoutError))
                else:
                    require(str(error) == "unverified dispatch")
            else:
                raise RuntimeError("expected interruption")
        with journal(home) as history:
            require(completed == [True] and history.pending(project) == (1, phase))
            try:
                history.ready(fresh)
            except PermissionError:
                pass
            else:
                raise RuntimeError("replacement allowed too early")
            print("DRILL only. One verified marker exit 0. No confirmed delivery.")
            review(history, ["status"], recheck)
            args = decision().split()
            require(args == ["retire-reviewed", "1", phase])
            review(history, args, recheck)
        with journal(home) as history:
            require(history.pending(project) is None)
            require(history.db.execute("SELECT phase FROM markers").fetchall() == [("retired",)])
            history.ready(fresh)
            try:
                history.ready(DEMO)
            except PermissionError:
                print("PASS old ticket denied, fresh ticket eligible, no retry")
            else:
                raise RuntimeError("replay allowed")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("dispatching", "result"):
        sys.exit("Choose dispatching or result")
    with bound() as recheck:
        drill(sys.argv[1], recheck, lambda: input("Enter reviewed drill decision: "))


if __name__ == "__main__":
    try:
        main()
    except (OSError, EOFError, RuntimeError, ValueError, TypeError, KeyError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP drill incomplete. No retry.")
