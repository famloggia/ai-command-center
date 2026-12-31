"""Offline recovery drills. No user paths, credentials or live operations."""
import json
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from acc import storage
from acc.bridge import DEMO
from acc.github import Mapping
from acc.github_sync import Sync
from acc.journal import journal
from acc.portfolio import observe
from acc.registry import Registry
from acc.retention import export
from acc.usage import record, summary
from contracts.v1 import require
from scripts.check_recovery import demo as recovery_demo

ROOT = Path(__file__).resolve().parents[1]


def snapshot(registry):
    with registry.connection() as db:
        db.execute("BEGIN")
        storage.verify(db)
        return tuple(db.execute(f"SELECT * FROM {name} ORDER BY 1").fetchall()
                     for name in ("projects", "changes", "observations"))


def interrupted(folder, migration=False):
    """Exit only a disposable child, after a write and before commit."""
    code = """
import os, sqlite3, sys
sys.path.insert(0, sys.argv[1])
from acc.storage import migrate
db = sqlite3.connect("file:projects.sqlite?mode=rw", uri=True)
if sys.argv[2] == "migration":
    migrate(db)
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        sys.exit(1)
else:
    db.execute("BEGIN IMMEDIATE")
    if db.execute("UPDATE projects SET archived=1 WHERE id='project_a'").rowcount != 1:
        sys.exit(1)
if db.in_transaction and db.execute("SELECT COUNT(*) FROM changes").fetchone()[0] > 0:
    os._exit(73)
"""
    result = subprocess.run([sys.executable, "-I", "-c", code, str(ROOT),
                             "migration" if migration else "edit"],
                            cwd=folder, capture_output=True, timeout=10)
    require(result.returncode == 73, "interruption not reached")


def migration_drill(root):
    folder = root / "legacy"
    folder.mkdir(mode=0o700)
    path = folder / "projects.sqlite"
    path.touch(mode=0o600)
    row = ("project_a", str(root), json.dumps(dict(name="Legacy", owners=["team"],
                                                   repository="demo/legacy", settings={})), 1)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE projects(id TEXT PRIMARY KEY NOT NULL, workspace TEXT UNIQUE NOT NULL,
                    details TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0)""")
        db.execute("INSERT INTO projects VALUES(?,?,?,?)", row)
        schema = db.execute("SELECT * FROM sqlite_master ORDER BY name").fetchall()
    interrupted(folder, migration=True)
    with closing(sqlite3.connect(path)) as db:
        require(db.execute("PRAGMA user_version").fetchone() == (0,)
                and db.execute("SELECT * FROM sqlite_master ORDER BY name").fetchall() == schema
                and db.execute("SELECT * FROM projects").fetchall() == [row], "rollback failed")
    for _ in range(2):
        projects, changes, _ = snapshot(Registry(folder))
        require(projects == [row] and [c[2] for c in changes] == ["baseline"], "migration replay")


def seed(root):
    reg = Registry(root / "catalog")
    for n, letter in enumerate(("a", "b"), 1):
        workspace = root / letter
        workspace.mkdir()
        key = "project_" + letter
        reg.change("create", key, dict(name=letter, repository="studio/" + letter,
                                       workspace=str(workspace), owners=["team"]))
        observe(reg, key, dict(observed="2026-01-01T00:00:00Z", release="R1", agents=n,
                               items=[dict(id=n, eligible=True, release="R1", state="TODO")]),
                datetime(2026, 1, 2, tzinfo=timezone.utc))
    reg.change("archive", "project_b", {})
    return reg


def rejected(source, target):
    try:
        storage.recover(source, target)
    except (ValueError, sqlite3.DatabaseError):
        require(not target.exists(), "incomplete restore")
        return
    raise ValueError("damage not detected")


def catalog_drill(root):
    reg = seed(root)
    baseline = snapshot(reg)
    interrupted(reg.path.parent)
    restarted = Registry(reg.path.parent)
    require(snapshot(restarted) == baseline, "uncommitted edit retained")
    backup = root / "backup.sqlite"
    with restarted.connection() as db:
        storage.publish(db, backup)
    original = backup.read_bytes()
    # Corrupt only new, independent fixture files.
    truncated = root / "short.sqlite"
    truncated.touch(mode=0o600)
    truncated.write_bytes(original[:100])
    rejected(truncated, root / "bad-physical")
    logical = root / "logical.sqlite"
    logical.touch(mode=0o600)
    logical.write_bytes(original)
    with closing(sqlite3.connect(logical)) as db, db:
        db.execute("UPDATE observations SET payload='{}' WHERE project_id='project_a'")
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "fixture failure")
    rejected(logical, root / "bad-logical")
    restarted.change("edit", "project_a", {"name": "Later"})
    later = snapshot(restarted)
    require(later != baseline, "missing edit")
    target = root / "restored"
    storage.recover(backup, target)
    restored = Registry(target)
    require(snapshot(restored) == baseline, "restore mismatch")
    restored.change("edit", "project_a", {"name": "Recovered"})
    changed = snapshot(restored)
    require(changed[0][0] != baseline[0][0] and changed[0][1] == baseline[0][1]
            and changed[1][:-1] == baseline[1] and changed[1][-1][1] == "project_a"
            and changed[2] == baseline[2], "cross-project change")
    require(snapshot(restarted) == later and backup.read_bytes() == original, "source changed")


def network_drill():
    mapping = Mapping("project_sample", "demo/sample", 1, 2, "public")
    sync = Sync(mapping)
    incomplete = dict(id=1, number=1, title="Incomplete", state="open")
    # Disconnect between the milestone and issue pages. Restart from page one.
    responses = [([incomplete], ""), ConnectionError(), ([], ""), ([], "")]
    with patch("acc.github_sync.verify"), patch("acc.github_sync.time.sleep"), \
            patch("acc.github_sync.request", side_effect=responses) as fetch:
        result = sync.read(retry_offline=True)
        require(not result.milestones and not result.issues and fetch.call_count == 4
                and fetch.call_args_list[0] == fetch.call_args_list[2]
                and [(e.attempt, e.result) for e in sync.events] == [(1, "offline"), (2, "synced")],
                "partial response retained")


def telemetry_drill(root):
    local = DEMO.session
    other = replace(local, project_id="project_other")
    with journal(root) as history:
        record(history, local, "first", dict(inputTokens=3))
        record(history, other, "second", dict(inputTokens=11))
    with journal(root, readonly=True) as history:
        for session, value in ((local, 3), (other, 11)):
            totals = summary(history, session.project_id, session)
            require(totals["metrics"]["inputTokens"]["total"] == value, "mixed receipts")
        output = root / "daily.json"
        export(history, output)
        rows = json.loads(output.read_bytes())
        require(len(rows) == 1 and rows[0]["receipts"] == 1 and rows[0]["inputTokens"] == 3,
                "mixed export")


def run():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        catalog_drill(root)
        migration_drill(root)
        network_drill()
        telemetry_drill(root)
        steps = recovery_demo(root / "dispatch.sqlite")
        require([s["result"] for s in steps].count("retry") == 1 and steps[-1]["state"] == "manual",
                "retry limit")
    return dict(mode="synthetic", projects=2, crash="rolled_back", migration="rolled_back_then_replayed",
                network="partial_discarded", rejected=["truncated", "invalid_observation"],
                restore="exact", isolation="preserved", telemetry="scoped", retries=1, escalation="manual")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        print(json.dumps(run(), sort_keys=True))
    except (ValueError, OSError, RuntimeError, sqlite3.Error, subprocess.SubprocessError, KeyError, TypeError):
        sys.exit("STOP incomplete synthetic recovery checks")
