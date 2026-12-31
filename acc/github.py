"""Read-only GitHub identity and repository checks. No discovery or writes."""
import argparse
import getpass
import http.client
import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import warnings
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from acc.current_session import ROOT, project_directory
from contracts.v1 import identifier, unique_fields

LOGIN = r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}"
LIMIT = 256 * 1024


def check(ok):
    if not ok:
        raise ValueError("unverified GitHub mapping")


def positive(value):
    return type(value) is int and value > 0


@dataclass(frozen=True)
class Mapping:
    project_id: str
    repository: str
    repository_id: int
    owner_id: int
    visibility: str
    account: Optional[str] = None
    account_id: Optional[int] = None

    def __post_init__(self):
        identifier(self.project_id, "project")
        check(re.fullmatch(LOGIN + r"/[a-zA-Z0-9_.-]{1,100}", self.repository))
        check(self.repository.split("/")[1] not in (".", ".."))
        check(positive(self.repository_id) and positive(self.owner_id))
        check(self.visibility in ("public", "private"))
        if self.account is None:
            check(self.account_id is None and self.visibility == "public")
        else:
            check(re.fullmatch(LOGIN, self.account) and positive(self.account_id))


CURRENT = Mapping("project_acc", "famloggia/ai-command-center", 1518406793, 245528645, "public")


def private_file(path):
    parent = path.parent.lstat()
    info = path.lstat()
    check(stat.S_ISDIR(parent.st_mode) and stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    check(all(s.st_uid == os.geteuid() and not s.st_mode & 0o077 for s in (parent, info)))


def registered(store, approval):
    """Match separate operator pins to an active catalog entry without opening its workspace."""
    path = store / "projects.sqlite"
    private_file(path)
    private_file(approval)
    check(ROOT not in approval.resolve().parents and approval.stat().st_size <= 4096)
    mapping = Mapping(**json.loads(approval.read_text(encoding="utf-8"), object_pairs_hook=unique_fields))
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        check(db.execute("PRAGMA user_version").fetchone() == (1,))
        row = db.execute("SELECT details FROM projects WHERE id=? AND archived=0",
                         (mapping.project_id,)).fetchone()
        check(row and json.loads(row[0], object_pairs_hook=unique_fields)["repository"] == mapping.repository)
    return mapping


class AccessDenied(ValueError):
    pass


class RateLimit(ValueError):
    pass


def request(path, credential, limit=LIMIT):
    # Fixed TLS host, no proxy, redirect following, cookies or HTTP debug output.
    headers = {"User-Agent": "AI-Command-Center", "Accept": "application/vnd.github+json"}
    if credential is not None:
        headers["Authorization"] = "Bearer " + credential
    with closing(http.client.HTTPSConnection("api.github.com", timeout=10)) as client:
        client.set_debuglevel(0)
        client.request("GET", path, headers=headers)
        with client.getresponse() as response:
            if response.status == 429 or (response.status == 403 and (
                    response.headers.get("X-RateLimit-Remaining") == "0"
                    or response.headers.get("Retry-After") is not None)):
                raise RateLimit("GitHub rate limit")
            if response.status in (401, 403, 404):
                raise AccessDenied("GitHub access unavailable")
            check(response.status == 200 and response.headers.get_content_type() == "application/json")
            body = response.read(limit + 1)
            check(len(body) <= limit)
            data = json.loads(body, object_pairs_hook=unique_fields)
            return data, response.headers.get("Link", "")


def get(path, credential):
    data, _ = request(path, credential)
    check(type(data) is dict)
    return data


def verify(mapping, credential=None):
    """A successful check permits no write operations and stores no response."""
    check(isinstance(mapping, Mapping))
    if mapping.account is not None:
        check(type(credential) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,512}", credential))
        user = get("/user", credential)
        check(user.get("type") == "User" and user.get("login") == mapping.account
              and positive(user.get("id")) and user["id"] == mapping.account_id)
    else:
        check(credential is None)
    repo = get("/repos/" + mapping.repository, credential)
    owner = repo["owner"]
    check(type(owner) is dict and owner.get("login") == mapping.repository.split("/")[0]
          and positive(owner.get("id")) and owner["id"] == mapping.owner_id)
    check(repo.get("full_name") == mapping.repository and positive(repo.get("id"))
          and repo["id"] == mapping.repository_id and repo.get("visibility") == mapping.visibility
          and repo.get("private") is (mapping.visibility == "private")
          and repo.get("disabled") is False)
    if mapping.account is not None:
        permissions = repo.get("permissions")
        if type(permissions) is not dict or permissions.get("pull") is not True:
            raise AccessDenied("GitHub read access unavailable")
    return dict(identity="verified" if mapping.account else "anonymous", owner="verified",
                repository="verified", visibility=mapping.visibility, access="read-only")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid GitHub options. See --help.\n")


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--current", action="store_true", help="check the public Command Center origin")
    mode.add_argument("--approval", type=Path, help="private operator mapping file")
    parser.add_argument("--store", type=Path, help="existing private catalog directory")
    parser.add_argument("--sync", action="store_true", help="read issues and milestones")
    parser.add_argument("--audit-file", type=Path, help="new file in a private directory outside the checkout")
    parser.add_argument("--retry-offline", action="store_true", help="retry a disconnected sync once")
    parser.add_argument("--project", type=int, help="approved owner Project number")
    parser.add_argument("--fields", type=int, nargs="+", help="approved field IDs")
    args = parser.parse_args()
    check(args.sync or (not args.retry_offline and args.audit_file is None))
    check((args.project is None) == (args.fields is None))
    check(args.project is None or (args.sync and not args.current))

    def load():
        if args.current:
            check(args.store is None and Path.cwd().resolve() == ROOT)
            project_directory(ROOT)
            return CURRENT
        return registered(args.store or Path.home() / ".ai-command-center", args.approval)

    mapping = load()
    credential = None
    if mapping.account:
        check(sys.stdin.isatty())
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            credential = getpass.getpass("GitHub read-only credential (hidden): ")
    if args.sync:
        from acc.github_sync import Sync, audit_output
        with audit_output(args.audit_file) as audit:
            sync = Sync(mapping, args.project, tuple(args.fields or ()), audit=audit,
                        actor="cli", recheck=load)
            snapshot = sync.read(credential, retry_offline=args.retry_offline)
        print(json.dumps(snapshot.summary()))
    else:
        print(json.dumps(verify(mapping, credential)))


def run():
    try:
        main()
    except AccessDenied:
        sys.exit("STOP GitHub access unavailable. Check existing permissions.")
    except RateLimit:
        sys.exit("STOP GitHub rate limit. Wait before retrying.")
    except (OSError, RuntimeError, TypeError, ValueError, KeyError, EOFError, KeyboardInterrupt,
            http.client.HTTPException, sqlite3.Error, subprocess.SubprocessError, getpass.GetPassWarning):
        sys.exit("STOP GitHub mapping unverified. Check identity, approval and access.")


if __name__ == "__main__":
    from acc.github import run
    run()
