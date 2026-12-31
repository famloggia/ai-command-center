"""Check the account on the automatic transport without starting a turn."""
import subprocess
import sys

from acc.current_session import bound, require
from acc.subscription import endpoint


def main():
    if sys.argv[1:]:
        sys.exit("No arguments accepted")
    with bound() as recheck, endpoint(recheck) as client:
        client.gate()
        recheck()
        require(client.calls == 0)
    print("PASS matching authenticated account and existing developer, zero model turns")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP sender binding unavailable")
