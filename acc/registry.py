"""Private project catalog. Workspace references never authorize operations."""
import argparse
import json
import os
import re
import sqlite3
import stat
import sys
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4

from acc import storage
from contracts.v1 import identifier, unique_fields

FIELDS = {"name", "workspace", "owners", "repository", "settings"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(value):
    return (isinstance(value, str) and 0 < len(value) <= 120
            and value == value.strip() and value.isprintable())


def validate(project):
    require(label(project["name"]), "invalid name")
    owners = project["owners"]
    require(isinstance(owners, list) and owners and all(map(label, owners))
            and len(set(owners)) == len(owners), "invalid owners")
    repo = project["repository"]
    require(isinstance(repo, str) and re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}", repo)
        and repo.split("/")[1] not in (".", ".."), "expected owner/repository")
    settings = project["settings"]
    require(isinstance(settings, dict) and set(settings) <= {"color", "description"},
            "unsupported settings")
    if "color" in settings:
        require(isinstance(settings["color"], str) and
                re.fullmatch(r"#[a-fA-F0-9]{6}", settings["color"]), "invalid color")
    if "description" in settings:
        require(label(settings["description"]), "invalid description")


def location(value):
    require(isinstance(value, str) and Path(value).is_absolute(), "absolute path required")
    try:
        path = Path(value).resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        raise ValueError("invalid workspace") from None
    require(path != path.parent and path.is_dir() and os.access(path, os.R_OK | os.X_OK),
            "invalid workspace")
    return str(path)


class Registry:
    def __init__(self, directory):
        root = Path(directory).absolute()
        root.mkdir(mode=0o700, exist_ok=True)
        require(not root.is_symlink() and root.is_dir() and root.stat().st_uid == os.getuid()
                and not root.stat().st_mode & 0o077, "private directory required")
        self.path = root / "projects.sqlite"
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            require(self.path.is_file() and info.st_uid == os.getuid() and info.st_nlink == 1
                    and not info.st_mode & 0o077, "private database required")
            self._identity = info.st_dev, info.st_ino
        finally:
            os.close(fd)
        with self.connection() as db:
            storage.migrate(db)

    @contextmanager
    def connection(self):
        root = self.path.parent.lstat()
        info = self.path.lstat()
        require(stat.S_ISDIR(root.st_mode) and stat.S_ISREG(info.st_mode)
                and root.st_uid == info.st_uid == os.getuid()
                and not (root.st_mode | info.st_mode) & 0o077
                and info.st_nlink == 1 and (info.st_dev, info.st_ino) == self._identity,
                "catalog access changed")
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            yield db

    @staticmethod
    def read(row):
        require(row is not None, "unknown project")
        key, workspace, details, archived = row
        return dict(json.loads(details), id=key, workspace=workspace, archived=bool(archived))

    def list_projects(self, include_archived=False):
        with self.connection() as db:
            rows = db.execute("SELECT id,workspace,details,archived FROM projects "
                              "WHERE archived=0 OR ? ORDER BY id", (include_archived,))
            return [self.read(row) for row in rows]

    def change(self, action, key, data):
        require(action in ("create", "edit", "archive", "restore"), "unknown action")
        require(isinstance(key, str), "invalid id")
        identifier(key, "project")
        require(isinstance(data, dict) and data.keys() <= FIELDS, "unknown field")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id,workspace,details,archived FROM projects WHERE id=?",
                             (key,)).fetchone()
            if action == "create":
                require(row is None, "duplicate id")
                project = {"settings": {}, **data}
                require(project.keys() == FIELDS, "missing project fields")
            else:
                project = self.read(row)
                project.pop("id")
                archived = project.pop("archived")
                require(archived == (action == "restore"), "invalid lifecycle transition")
                require(bool(data) == (action == "edit"), "unexpected or missing changes")
                project.update(data)
            if action != "archive":
                validate(project)
                project["workspace"] = location(project["workspace"])
            workspace = project.pop("workspace")
            try:
                db.execute("""INSERT INTO projects(id,workspace,details,archived) VALUES(?,?,?,?)
                              ON CONFLICT(id) DO UPDATE SET workspace=excluded.workspace,
                              details=excluded.details, archived=excluded.archived""",
                           (key, workspace, json.dumps(project), action == "archive"))
            except sqlite3.IntegrityError:
                raise ValueError("workspace already registered") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list").add_argument("--all", action="store_true")
    commands.add_parser("create").add_argument("id", nargs="?")
    for action in ("edit", "archive", "restore"):
        commands.add_parser(action).add_argument("id")
    commands.add_parser("history").add_argument("id")
    for action in ("backup", "export"):
        commands.add_parser(action).add_argument("destination")
    commands.add_parser("recover").add_argument("source")
    parser.add_argument("--store", type=Path, default=Path.home() / ".ai-command-center")
    args = parser.parse_args()
    if args.action == "recover":
        storage.recover(args.source, args.store)
        return
    registry = Registry(args.store)
    if args.action in ("backup", "export", "history"):
        with registry.connection() as db:
            if args.action == "history":
                print(json.dumps(storage.history(db, args.id), indent=2))
            else:
                storage.publish(db, args.destination, as_json=args.action == "export")
        return
    if args.action == "list":
        print(json.dumps(registry.list_projects(args.all), indent=2))
        return
    data = {}
    if args.action in ("create", "edit"):
        data = json.load(sys.stdin, object_pairs_hook=unique_fields)
    key = args.id or "project_" + uuid4().hex
    registry.change(args.action, key, data)
    print(key)


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError, RuntimeError):
        sys.exit("Registry operation failed. Check input, lifecycle and storage permissions.")
