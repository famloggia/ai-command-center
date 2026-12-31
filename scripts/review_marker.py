"""Local operator review. Never infer execution or resend the marker."""
import subprocess
import sys

from acc.bridge import DEMO
from acc.current_session import bound
from acc.journal import journal


def review(history, args, recheck):
    project = DEMO.session.project_id
    if args == ["status"]:
        pending = history.pending(project)
        if pending:
            print("REVIEW", *pending)
        else:
            print("No unresolved marker")
    elif len(args) == 3 and args[0] == "retire-reviewed":
        seq = int(args[1])
        if (not 0 < seq < 2**63 or args[1] != str(seq)
                or args[2] not in ("dispatching", "result")):
            raise ValueError("use exact review sequence and phase")
        recheck()
        history.retire(project, seq, args[2])
        print("Retired without confirming or retrying")
    else:
        raise ValueError("invalid review request")


if __name__ == "__main__":
    try:
        with bound() as check, journal() as history:
            review(history, sys.argv[1:], check)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, OverflowError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP review incomplete. Check status and binding.")
