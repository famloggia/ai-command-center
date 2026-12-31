"""Loopback-only portfolio. No remote calls or browser write endpoints."""
import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from acc.progress import progress
from acc.registry import Registry, label, require
from contracts.v1 import unique_fields

UTC = timezone.utc
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def observe(registry, key, sample, now):
    require(type(sample) is dict and set(sample) == {"observed", "release", "agents", "items"},
            "invalid snapshot")
    require(isinstance(sample["observed"], str), "invalid time")
    stamp = datetime.strptime(sample["observed"], FORMAT).replace(tzinfo=UTC)
    require(stamp <= now and stamp.strftime(FORMAT) == sample["observed"], "invalid time")
    agents = sample["agents"]
    require(agents is None or type(agents) is int and agents >= 0, "invalid count")
    require(label(sample["release"]), "missing release")
    progress(sample["items"], sample["release"])
    with registry.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        require(db.execute("SELECT 1 FROM projects WHERE id=? AND archived=0",
                           (key,)).fetchone(), "project unavailable")
        db.execute("INSERT INTO observations(project_id,observed,payload) VALUES(?,?,?)",
                   (key, sample["observed"], json.dumps(sample)))


def summary(name, repo, archived, latest, prior=None):
    latest = latest or {}
    return dict(name=name, repo=repo, archived=bool(archived), agents=latest.get("agents"),
                observed=latest.get("observed"), release=latest.get("release"),
                **progress(latest.get("items"), latest.get("release"), (prior or {}).get("items")))


def portfolio(registry):
    rows = []
    with registry.connection() as db:
        db.execute("BEGIN")
        for key, details, archived in db.execute("SELECT id,details,archived FROM projects"):
            project = json.loads(details)
            samples = [json.loads(r[0]) for r in db.execute(
                "SELECT payload FROM observations WHERE project_id=? ORDER BY observed DESC LIMIT 2",
                (key,))]
            rows.append(summary(project["name"], project["repository"], archived,
                                *(samples or [None])))
    return rows


def demo(now):
    rows = []
    for name, release, done, total, agents, age in [
        ("Aurora", "R2", 18, 24, 3, 5), ("Beacon", "R1", 7, 14, 2, 45),
        ("Cirrus", "R3", 15, 16, 1, 1800), ("Delta", "R1", 3, 12, 0, 12),
        ("Forma", "R0", 0, 0, None, 25), ("Lumen", None, 0, 0, None, 0),
        ("Orbit", "R4", 12, 12, 0, 150)]:
        items = [dict(id=i+1, eligible=True, release=release,
                      state="DONE" if i < done else "TODO", verified=i < done,
                      revision="a"*40 if i < done else None) for i in range(total)]
        sample = dict(release=release, agents=agents, items=items,
                      observed=(now - timedelta(minutes=age)).strftime(FORMAT))
        rows.append(summary(name, "studio/" + name.lower(), name == "Orbit",
                            sample if release else None))
    return rows


def render(rows, synthetic):
    template = Path(__file__).with_name("portfolio.html").read_text(encoding="utf-8")
    payload = json.dumps(dict(rows=rows, synthetic=synthetic)).replace("<", "\\u003c")
    return template.replace("__DATA__", payload).encode()


def serve(registry, sample, port):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                return self.send_error(403)
            if self.path != "/":
                return self.send_error(404)
            try:
                rows = sample if sample is not None else portfolio(registry)
                body = render(rows, sample is not None)
            except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
                return self.send_error(500)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true")
    mode.add_argument("--observe", metavar="PROJECT")
    parser.add_argument("--store", type=Path, default=Path.home() / ".ai-command-center")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    now = datetime.now(UTC)
    if args.observe:
        observe(Registry(args.store), args.observe,
                json.load(sys.stdin, object_pairs_hook=unique_fields), now)
    else:
        serve(None if args.demo else Registry(args.store), demo(now) if args.demo else None,
              args.port)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, sqlite3.Error, ValueError, OverflowError):
        sys.exit("Check catalog, project, snapshot fields, UTC time and local port.")
