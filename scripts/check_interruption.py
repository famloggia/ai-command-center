"""One included-usage interruption probe on a new ephemeral thread only."""
import subprocess
import sys

from acc.current_session import bound
from acc.subscription import endpoint


def main():
    if sys.argv[1:]:
        sys.exit("No arguments accepted")
    with bound() as recheck:
        with endpoint(recheck) as client:
            client.interrupt_probe()
        recheck()
    print("PASS isolated start, interrupt acknowledgement, interrupted terminal and developer recheck")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP interruption unverified. No retry.")
