"""Read-only, point-in-time cost check. No thread creation or model request."""
import json
import subprocess
import sys

from acc.bridge import DEMO
from acc.costs import CostDenied
from acc.current_session import bound
from acc.journal import journal
from acc.usage import summary


def report():
    result = dict(paid_execution="disabled", charges="unavailable",
                  remaining_quota="unavailable", token_usage=None,
                  included_usage="unconfirmed")
    try:
        with journal(readonly=True) as history:
            result["token_usage"] = summary(history, DEMO.session.project_id)
    except (OSError, RuntimeError, ValueError):
        pass
    try:
        with bound():
            result["included_usage"] = "confirmed_at_check"
    except CostDenied as exc:
        result["stop"] = str(exc)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        result["stop"] = "developer or subscription unavailable"
    return result


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Read-only check accepts no options")
    data = report()
    print(json.dumps(data, indent=2))
    sys.exit(1 if "stop" in data else 0)
