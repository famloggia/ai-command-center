"""Read-only preflight for the existing developer. Never starts a turn."""
import fcntl
import os
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

from acc.codex_probe import Wire

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://github.com/famloggia/ai-command-center.git"


def require(condition):
    if not condition:
        raise RuntimeError("Developer binding or included usage unavailable")


def included(account, usage):
    require(account["account"]["type"] == "chatgpt")
    limits = usage["rateLimits"]
    require(usage.get("ordinaryUsageAllowed") is True)
    require(limits.get("planType") in {"plus", "pro", "prolite"})
    require(limits["credits"]["hasCredits"] is False and limits["credits"]["unlimited"] is False)
    require(not limits.get("spendControlReached") and not limits.get("rateLimitReachedType"))


def validate(account, usage, thread, expected, root):
    included(account, usage)
    require(expected and thread["id"] == expected and thread["modelProvider"] == "openai")
    require(not thread["turns"] and Path(thread["cwd"]).resolve(strict=True) == root)


def check(expected):
    require(expected and Path.cwd().resolve() == ROOT)
    remote = subprocess.check_output(["git", "remote", "get-url", "origin"],
                                     stderr=subprocess.DEVNULL, text=True, timeout=5)
    require(remote.strip() == ORIGIN)
    with subprocess.Popen(["codex", "app-server", "--listen", "stdio://"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        try:
            wire = Wire(process, ROOT)
            deadline = time.monotonic() + 20

            def read(number, method, **params):
                wire.send(dict(id=number, method=method, params=params))
                while True:
                    message = wire.receive(deadline)
                    if message.get("id") == number and "method" not in message:
                        return message["result"]

            read(1, "initialize", clientInfo=dict(name="acc_current", version="1"))
            wire.send(dict(method="initialized"))
            account = read(2, "account/read", refreshToken=False)
            usage = read(3, "account/rateLimits/read")
            thread = read(4, "thread/read", threadId=expected, includeTurns=False)["thread"]
            validate(account, usage, thread, expected, ROOT)
        finally:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()


@contextmanager
def exclusive(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


@contextmanager
def bound():
    with exclusive(ROOT):
        expected = os.getenv("CODEX_THREAD_ID")
        check(expected)
        yield lambda: check(expected)


if __name__ == "__main__":
    try:
        with bound():
            print("PASS existing Codex thread, project root, ChatGPT login and included usage")
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        raise SystemExit("STOP developer session or included usage unverified")
