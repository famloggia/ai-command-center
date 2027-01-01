"""Isolated macOS diagnostic. No pilot, account, provider or ledger imports."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIAGNOSTIC = ("Verifica locale ACC-047 su macOS. Solo autenticazione diagnostica. "
              "Nessun collaudo, nessun accesso AI, nessuna autorizzazione al consumo.")
CODES = {20: "unavailable", 21: "user-cancelled", 22: "system-cancelled",
         23: "authentication-failed", 24: "interaction-unavailable",
         25: "locked-out", 26: "native-error"}


def check_native(reason, timeout=90):
    result = subprocess.run(
        ["/usr/bin/swift", str(ROOT / "scripts" / "pilot_owner.swift"), reason],
        cwd=ROOT, env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, check=True)
    if result.stdout != reason.encode():
        raise RuntimeError("unexpected authentication response")


def failure(exc):
    if isinstance(exc, subprocess.TimeoutExpired):
        return "timeout"
    if isinstance(exc, subprocess.CalledProcessError):
        return CODES.get(exc.returncode, "helper-error")
    if isinstance(exc, OSError):
        return "helper-unavailable"
    if isinstance(exc, KeyboardInterrupt):
        return "interrupted"
    return "invalid-response"


def main():
    args = sys.argv[1:]
    if args == ["--availability"]:
        reason, label = "--availability", "policy-available"
    elif args == ["--authenticate"] and sys.stdin.isatty():
        reason, label = DIAGNOSTIC, "diagnostic-authenticated"
    else:
        sys.exit("STOP select --availability or interactive --authenticate")
    try:
        check_native(reason, timeout=180)
    except (OSError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        sys.exit("STOP macOS diagnostic " + failure(exc))
    print("PASS macOS " + label + ". No pilot authorization.")


if __name__ == "__main__":
    main()
