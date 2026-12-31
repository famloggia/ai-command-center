"""Versioned local storage and private, no-clobber recovery operations."""
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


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


def verify(db):
    if (db.execute("PRAGMA user_version").fetchone() != (1,)
            or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone()):
        raise ValueError("invalid backup")
    for table in ("projects", "changes", "observations"):
        db.execute(f"SELECT * FROM {table} LIMIT 0")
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
