"""Loopback-only portfolio. No remote calls or browser write endpoints."""
import argparse
import base64
import getpass
import hmac
import json
import re
import sqlite3
import sys
import warnings
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from urllib.parse import parse_qsl

from acc.console import snapshot
from acc.team_ui import render as render_team
from acc.approvals import render as render_approvals
from acc.dashboard import dashboard
from acc.progress import InvalidRelease, progress, scope
from acc.storage import verify
from acc.resources import sample as resource_sample
from acc.registry import Registry, label, require
from contracts.v1 import unique_fields

UTC = timezone.utc
FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def observe(registry, key, sample, now):
    required = {"observed", "release", "agents", "items"}
    optional = {"roster", "sessions", "tokens"}
    require(type(sample) is dict and required <= set(sample) <= required | optional,
            "invalid snapshot")
    for field in ("sessions", "tokens"):
        count = sample.get(field)
        require(count is None or type(count) is int and 0 <= count < 2**53, "invalid metric")
    roster = sample.get("roster")
    if roster is not None:
        require(type(roster) is list and len(roster) == sample["agents"]
                and all(isinstance(alias, str) and re.fullmatch("[A-Za-z0-9_-]{1,40}", alias)
                        for alias in roster) and len(set(roster)) == len(roster), "invalid roster")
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
    items = latest.get("items")
    leaves = scope(items, latest.get("release"))
    backlog = None if items is None else [
        dict(number=str(item["id"]), state=item.get("state"), release=item["release"],
             counted=item["id"] in leaves,
             accepted=bool(item.get("state") == "DONE" and item.get("verified")
                           and item.get("revision"))) for item in items]
    timeline = [(s["observed"], "Rilevazione") for s in (latest, prior) if s]
    return dict(backlog=backlog, timeline=timeline, roster=latest.get("roster"),
                sessions=latest.get("sessions"), tokens=latest.get("tokens"), name=name, repo=repo, archived=bool(archived), agents=latest.get("agents"),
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
            # Preserve old observations on disk. Never substitute an older
            # score for an ambiguous current observation.
            for index, sample in enumerate(samples):
                try:
                    scope(sample["items"], sample["release"])
                except InvalidRelease:
                    samples[index] = dict(sample, items=None, release="Release da correggere")
            rows.append(summary(project["name"], project["repository"], archived,
                                *(samples or [None])))
            events = db.execute(
                "SELECT recorded,action FROM changes WHERE project_id=? "
                "ORDER BY seq DESC LIMIT 20", (key,))
            actions = {"baseline": "Migrazione", "create": "Creazione", "edit": "Modifica",
                       "archive": "Archiviazione", "restore": "Ripristino"}
            timeline = rows[-1]["timeline"]
            timeline.extend((stamp.replace(" ", "T")+"Z", actions[action])
                            for stamp, action in events)
            timeline.sort(key=lambda event: event[0], reverse=True)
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
        if agents is not None:
            sample.update(roster=[f"{name}-{i+1}" for i in range(agents)],
                          sessions=agents+1, tokens=done*125)
        rows.append(summary(name, "studio/" + name.lower(), name == "Orbit",
                            sample if release else None))
    return rows


def render(rows, synthetic):
    template = Path(__file__).with_name("portfolio.html").read_text(encoding="utf-8")
    payload = json.dumps(dict(rows=rows, synthetic=synthetic)).replace("<", "\\u003c")
    return template.replace("__DATA__", payload).encode()


def private_access():
    """Read a temporary passphrase only through a hidden terminal prompt."""
    if not sys.stdin.isatty():
        raise ValueError("terminal required")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        phrase = getpass.getpass("Choose a temporary local passphrase (16-128 printable ASCII characters, no spaces). "
                                 "Use acc in the browser. Do not reuse a password: ")
    require(re.fullmatch(r"[!-~]{16,128}", phrase), "invalid local passphrase")
    return b"Basic " + base64.b64encode(b"acc:" + phrase.encode("ascii"))


def local_server(registry, sample, port, resources=False):
    require((registry is None) != (sample is None), "select one source")
    expected = private_access() if sample is None else None

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        timeout = 5

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            super().end_headers()

        def send_error(self, code, message=None, explain=None):
            # Never include the request line or a source exception in a response.
            self.close_connection = True
            self.send_response(code)
            if code == 401:
                self.send_header("WWW-Authenticate", 'Basic realm="ACC local"')
            self.send_header("Content-Length", "0")
            self.end_headers()

        def allowed(self):
            host = f"127.0.0.1:{self.server.server_port}"
            # A browser launcher can initiate cross-site navigation to the synthetic landing page.
            demo_entry = (expected is None and self.path == "/"
                          and self.headers.get_all("Sec-Fetch-Mode") == ["navigate"]
                          and self.headers.get_all("Sec-Fetch-Dest") == ["document"]
                          and self.headers.get_all("Sec-Fetch-Site") in (["cross-site"], ["same-site"]))
            site = self.headers.get_all("Sec-Fetch-Site", [])
            return (self.headers.get_all("Host") == [host]
                    and self.headers.get_all("Origin", []) in ([], ["http://" + host])
                    and (demo_entry or site in ([], ["same-origin"], ["none"])))

        def do_GET(self):
            if not self.allowed():
                return self.send_error(403)
            if expected is not None:
                values = self.headers.get_all("Authorization", [])
                if len(values) != 1 or not hmac.compare_digest(values[0].encode("latin1"), expected):
                    return self.send_error(401)
            route, _, query = self.path.partition("?")
            if route != "/usage-data" and self.path not in ("/", "/health", "/console", "/events", "/usage", "/team", "/approvals"):
                return self.send_error(404)
            try:
                mime = "text/html"
                if route == "/usage-data":
                    if (self.headers.get_all("X-ACC-Usage") != ["1"] or
                            self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"):
                        return self.send_error(403)
                    try:
                        fields = (parse_qsl(query, keep_blank_values=True, strict_parsing=True,
                                           max_num_fields=3) if query else [])
                        filters = dict(fields)
                        if len(filters) != len(fields) or filters.keys() - {"project", "session", "period"}:
                            return self.send_error(400)
                        data = dashboard(sample is not None, resources=resources, **filters)
                    except ValueError:
                        return self.send_error(400)
                    mime = "application/json"
                    body = json.dumps(data).encode()
                elif self.path == "/approvals":
                    body = render_approvals().encode()
                elif self.path == "/team":
                    body = render_team().encode()
                elif self.path == "/usage":
                    body = Path(__file__).with_name("usage.html").read_bytes()
                elif self.path == "/events":
                    if (self.headers.get_all("X-ACC-Console") != ["1"] or
                            self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin"):
                        return self.send_error(403)
                    mime = "application/json"
                    body = json.dumps(snapshot(sample is not None)).encode()
                elif self.path == "/console":
                    body = Path(__file__).with_name("console.html").read_bytes()
                else:
                    rows = sample if sample is not None else portfolio(registry)
                    if self.path == "/health":
                        mime = "application/json"
                        body = b'{"status":"ok"}'
                    else:
                        body = render(rows, sample is not None)
            except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError, OverflowError):
                return self.send_error(503, "Local source unavailable")
            self.send_response(200)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return HTTPServer(("127.0.0.1", port), Handler)


def serve(registry, sample, port, resources=False):
    with local_server(registry, sample, port, resources) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid local options. See --help for supported flags and types.\n")


def options(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="use synthetic data in memory")
    mode.add_argument("--observe", metavar="PROJECT", help="import one snapshot from stdin")
    parser.add_argument("--check", action="store_true", help="validate startup without serving")
    parser.add_argument("--dashboard-resources", action="store_true", help="show worker metrics on local usage page")
    parser.add_argument("--resources", action="store_true", help="print one private startup sample to stderr")
    parser.add_argument("--store", type=Path, help="private catalog directory")
    parser.add_argument("--port", type=int, help="loopback port (8765 by default, 0 for automatic)")
    args = parser.parse_args(argv)
    if args.dashboard_resources and (args.observe is not None or args.check):
        parser.exit(2, "Use --dashboard-resources when serving.\n")
    if args.observe is not None and (not args.observe or args.check or args.resources or args.port is not None):
        parser.exit(2, "Use --observe PROJECT without --check, --resources or --port.\n")
    if args.demo and args.store is not None:
        parser.exit(2, "Demo runs in memory. Omit --store.\n")
    if args.port is None:
        args.port = 8765
    if not 0 <= args.port <= 65535:
        parser.exit(2, "Port must be between 0 and 65535.\n")
    args.store = args.store or Path.home() / ".ai-command-center"
    return args


def main():
    args = options()
    if not (args.demo or args.observe or args.check or sys.stdin.isatty()):
        sys.exit("Private startup requires an interactive terminal.")
    now = datetime.now(UTC)
    try:
        registry = None if args.demo else Registry(args.store)
        sample = demo(now) if args.demo else None
        if registry:
            with registry.connection() as db:
                verify(db)
        if args.resources:
            print(json.dumps(resource_sample()), file=sys.stderr)
        if args.check:
            render(sample if args.demo else portfolio(registry), args.demo)
            print("OK ·", "demo" if args.demo else "local catalog", "· loopback only")
            return
    except (OSError, RuntimeError, sqlite3.Error, ValueError, KeyError, TypeError):
        sys.exit("Startup failed. Check private store permissions, catalog integrity and template.")
    if args.observe:
        observe(registry, args.observe, json.load(sys.stdin, object_pairs_hook=unique_fields), now)
    else:
        try:
            serve(registry, sample, args.port, args.dashboard_resources)
        except (ValueError, EOFError, getpass.GetPassWarning):
            sys.exit("Private startup requires a terminal and a valid temporary passphrase.")
        except OSError:
            sys.exit("Local server unavailable. Check loopback access or try --port 0.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, sqlite3.Error, ValueError, OverflowError):
        sys.exit("Check catalog, project, snapshot fields, UTC time and local port.")
