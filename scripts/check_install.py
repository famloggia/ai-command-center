"""Build twice, install offline and exercise a fresh, disposable Python environment."""
import hashlib
import json
import select
import subprocess
import sys
import tempfile
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ("-I", "-S", "-B")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def build(dest):
    subprocess.run([sys.executable, *FLAGS, ROOT / "distribution/build.py", dest],
                   check=True, timeout=20, capture_output=True)


def smoke(command, cwd, env):
    routes = {"/": b"Aurora", "/health": b'"ok"', "/team": b"__PLAN__",
              "/approvals": b"__MODEL__", "/usage": b"Consumi", "/console": b"Console",
              "/usage-data?period=7": b'"demo": true', "/events": b'"demo": true'}
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            require(select.select([process.stdout], [], [], 10)[0], "no startup response")
            url = urlsplit(process.stdout.readline().decode().strip())
            require(url.hostname == "127.0.0.1" and url.port, "not loopback")
            for route, marker in routes.items():
                with closing(HTTPConnection("127.0.0.1", url.port, timeout=5)) as client:
                    client.request("GET", route, headers={"X-ACC-Usage": "1", "X-ACC-Console": "1"})
                    response = client.getresponse()
                    body = response.read()
                    require(response.status == 200 and len(body) > 0, "route unavailable")
                    if route in ("/team", "/approvals"):
                        require(marker not in body and b"__SCRIPT__" not in body
                                and b"<script" in body, "unrendered page")
                    else:
                        require(marker in body, "unexpected response")
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    return len(routes)


def run(source=None, expected=None):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        home, base, cwd = root / "home", root / "local apps", root / "empty"
        for folder in (home, base, cwd):
            folder.mkdir(mode=0o700)
        archive = root / "acc.pyz"
        if source is None:
            build(archive)
            build(root / "second.pyz")
            data = archive.read_bytes()
            require(data == (root / "second.pyz").read_bytes(), "nonrepeatable build")
        else:
            data = source.read_bytes()
            require(hashlib.sha256(data).hexdigest() == expected, "different archive")
            archive.write_bytes(data)
        env = dict(HOME=str(home), PATH=str(root / "no-tools"), TMPDIR=str(root), LC_ALL="C")
        subprocess.run([sys.executable, "-I", "-m", "venv", "--without-pip", root / "env"],
                       cwd=cwd, env=env, capture_output=True, check=True, timeout=30)
        python = [root / "env/bin/python", *FLAGS]

        def execute(*args):
            return subprocess.run([*python, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, check=True, timeout=15).stdout

        execute("-c", "import sys,sqlite3; assert sys.flags.isolated and sys.flags.no_site")
        execute(archive, "install", base)
        app = base / "ai-command-center"
        launcher = app / "run.py"
        require(b"demo" in execute(launcher, "--check"), "wrong default")
        routes = smoke([*python, launcher], cwd, env)
        require(not list(home.iterdir()) and not list(cwd.iterdir()), "unexpected writes")
        fixture = home / "synthetic"
        execute(launcher, "--private-store", fixture, "--check")
        catalog = fixture / "projects.sqlite"
        before = catalog.read_bytes()
        execute(archive, "verify", base)
        execute(archive, "uninstall", base)
        require(not app.exists() and before and catalog.read_bytes() == before, "uninstall changed data")
        execute(archive, "install", base)
        execute(archive, "verify", base)
        require(b"demo" in execute(launcher, "--check") and catalog.read_bytes() == before, "reinstall failed")
        return dict(environment="isolated-python", fresh_os=False, third_party_packages=0,
                    archive_sha256=hashlib.sha256(data).hexdigest(), build_compared=source is None,
                    loopback_routes=routes, catalog_preserved=True, reinstall="pass")


if __name__ == "__main__":
    try:
        require(len(sys.argv) in (1, 3), "expected archive and reviewed digest")
        result = run() if len(sys.argv) == 1 else run(Path(sys.argv[1]), sys.argv[2])
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        sys.exit("STOP incomplete installation rehearsal.")
