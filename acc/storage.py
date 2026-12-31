"""Versioned local storage and private, no-clobber recovery operations."""
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from acc.progress import InvalidRelease, scope
from contracts.v1 import require, unique_fields

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def migrate(db):
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 1:
        return
    if version != 0:
        raise ValueError("unsupported schema")
    db.execute("""CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY NOT NULL, workspace TEXT UNIQUE NOT NULL,
        details TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0)""")
    db.execute("""CREATE TABLE changes (
        seq INTEGER PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
        action TEXT NOT NULL, recorded TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        workspace TEXT NOT NULL, details TEXT NOT NULL, archived INTEGER NOT NULL)""")
    db.execute("""INSERT INTO changes(project_id,action,workspace,details,archived)
                  SELECT id,'baseline',workspace,details,archived FROM projects""")
    for event, action in [
        ("INSERT", "'create'"),
        ("UPDATE", """CASE WHEN OLD.archived=NEW.archived THEN 'edit'
                       WHEN NEW.archived THEN 'archive' ELSE 'restore' END"""),
    ]:
        db.execute(f"""CREATE TRIGGER record_{event} AFTER {event} ON projects BEGIN
            INSERT INTO changes(project_id,action,workspace,details,archived)
            VALUES(NEW.id,{action},NEW.workspace,NEW.details,NEW.archived);
            END""")
    db.execute("""CREATE TABLE observations (
        seq INTEGER PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id),
        observed TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(project_id,observed))""")
    db.execute("PRAGMA user_version=1")


def history(db, key):
    rows = db.execute("""SELECT seq,action,recorded,workspace,details,archived FROM changes
                         WHERE project_id=? ORDER BY seq""", (key,))
    return [dict(seq=seq, action=action, recorded=when, workspace=path,
                 details=json.loads(data), archived=bool(archived))
            for seq, action, when, path, data, archived in rows]


def label(value):
    return (isinstance(value, str) and 0 < len(value) <= 120
            and value == value.strip() and value.isprintable())


def validate_observation(sample, now=None):
    """Check stored snapshots without comparing historical timestamps to the host clock."""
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
    stamp = datetime.strptime(sample["observed"], FORMAT).replace(tzinfo=timezone.utc)
    require((now is None or stamp <= now) and stamp.strftime(FORMAT) == sample["observed"], "invalid time")
    agents = sample["agents"]
    require(agents is None or type(agents) is int and agents >= 0, "invalid count")
    release = sample["release"]
    require(isinstance(release, str) and label(release.strip() if now is None else release),
            "invalid release")
    try:
        scope(sample["items"], sample["release"])
    except InvalidRelease:
        # Legacy padded labels stay on disk. Check the rest using a temporary copy.
        if now is not None:
            raise
        items = sample["items"]
        if isinstance(items, list):
            items = [dict(item, release=item["release"].strip())
                     if isinstance(item, dict) and isinstance(item.get("release"), str)
                     else item for item in items]
        scope(items, sample["release"].strip())


def verify(db):
    if (db.execute("PRAGMA user_version").fetchone() != (1,)
            or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone()):
        raise ValueError("invalid backup")
    for table in ("projects", "changes", "observations"):
        db.execute(f"SELECT * FROM {table} LIMIT 0")
    for observed, payload in db.execute("SELECT observed,payload FROM observations"):
        require(type(payload) is str, "invalid observation payload")
        sample = json.loads(payload, object_pairs_hook=unique_fields)
        validate_observation(sample)
        require(sample["observed"] == observed, "observation time mismatch")
    if db.execute("""SELECT 1 FROM projects p WHERE NOT EXISTS (
            SELECT 1 FROM changes c WHERE c.project_id=p.id AND
            c.seq=(SELECT max(seq) FROM changes WHERE project_id=p.id)
            AND c.workspace=p.workspace AND c.details=p.details AND c.archived=p.archived)
            """).fetchone():
        raise ValueError("inconsistent history")


def publish(db, destination, as_json=False):
    """Write a consistent snapshot in a private directory without overwriting."""
    dest = Path(destination)
    parent = dest.parent
    if parent.is_symlink() or parent.stat().st_uid != os.getuid() or parent.stat().st_mode & 0o077:
        raise ValueError("private destination directory required")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        path = Path(tmp) / "snapshot"
        path.touch(mode=0o600)
        if as_json:
            db.execute("BEGIN")
            verify(db)
            db.row_factory = sqlite3.Row
            try:
                result = {"version": 1}
                for table in ("projects", "changes", "observations"):
                    rows = [dict(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY 1")]
                    for row in rows:
                        field = "payload" if table == "observations" else "details"
                        row[field] = json.loads(row[field])
                    result[table] = rows
                path.write_text(json.dumps(result, indent=2), encoding="utf-8")
            finally:
                db.row_factory = None
        else:
            with closing(sqlite3.connect(path)) as copy:
                db.backup(copy)
                verify(copy)
        os.link(path, dest)


def recover(source, directory):
    """Restore a trusted local backup into a new directory only."""
    source = Path(source)
    target = Path(directory)
    if (source.is_symlink() or not source.is_file() or source.stat().st_uid != os.getuid()
            or source.stat().st_mode & 0o077):
        raise ValueError("private backup required")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        verify(db)
        target.mkdir(mode=0o700)
        try:
            publish(db, target / "projects.sqlite")
        except Exception:
            target.rmdir()
            raise
