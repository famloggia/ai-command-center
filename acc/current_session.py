"""Read-only preflight for the existing developer. Never starts a turn."""
import fcntl
import hashlib
import pwd
import stat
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


def project_directory(root):
    root = Path(root).resolve(strict=True)
    require(not any(key in os.environ for key in
                    ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR",
                     "GIT_CONFIG_PARAMETERS")))

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True,
                                       stderr=subprocess.DEVNULL, timeout=5).splitlines()

    require(git("rev-parse", "--show-toplevel") == [str(root)])
    require(git("config", "--local", "--get-all", "remote.origin.url") == [ORIGIN])
    require(git("remote", "get-url", "--all", "origin") == [ORIGIN])
    common, = git("rev-parse", "--git-common-dir")
    return (root / common).resolve(strict=True)


def principal(account):
    # Compare provider metadata in memory only. Never accept identity from a prompt.
    data = account["account"]
    value = data.get("email")
    require(data["type"] == "chatgpt" and isinstance(value, str)
            and value == value.strip() and value.count("@") == 1 and all(value.split("@")))
    return value


def check(expected, directory):
    require(expected and Path.cwd().resolve() == ROOT)
    require(os.getenv("CODEX_THREAD_ID") == expected)
    require(project_directory(ROOT) == directory)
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
            return principal(account)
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
def project_lock(root, home):
    """Use only the validated canonical origin, never an incoming project label."""
    directory = project_directory(root)
    key = hashlib.sha256(ORIGIN.encode()).hexdigest()
    target = home / (".ai-command-center-lock-" + key)
    target.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(target, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with exclusive(directory):
            yield directory
    finally:
        os.close(fd)


@contextmanager
def bound():
    home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    with project_lock(ROOT, home) as directory:
        expected = os.getenv("CODEX_THREAD_ID")
        owner = check(expected, directory)

        def recheck(sender=None):
            require(owner is not None)
            if sender is None:
                require(check(expected, directory) == owner)
            else:
                require(principal(sender) == owner)

        try:
            yield recheck
        finally:
            owner = None


if __name__ == "__main__":
    try:
        with bound():
            print("PASS existing Codex thread, project root, ChatGPT login and included usage")
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        raise SystemExit("STOP developer session or included usage unverified")
