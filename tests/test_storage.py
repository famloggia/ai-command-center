import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from acc import storage
from acc.registry import Registry


class StorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = self.root / "catalog"
        self.key = "project_alpha"
        self.data = dict(name="Alpha", owners=["team"], workspace=str(self.root),
                         repository="demo/alpha")

    def create(self):
        reg = Registry(self.store)
        reg.change("create", self.key, self.data)
        return reg

    def test_legacy_migration_and_reopen(self):
        self.store.mkdir(mode=0o700)
        path = self.store / "projects.sqlite"
        path.touch(mode=0o600)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE projects(id TEXT PRIMARY KEY NOT NULL, workspace TEXT "
                       "UNIQUE NOT NULL, details TEXT NOT NULL, archived INTEGER NOT NULL DEFAULT 0)")
            db.execute("INSERT INTO projects VALUES(?,?,?,1)", (self.key, str(self.root),
                       json.dumps(dict(name="Legacy", owners=["team"], repository="demo/old",
                                       settings={}))))
        for _ in range(2):
            reg = Registry(self.store)
            with reg.connection() as db:
                storage.verify(db)
                self.assertEqual([x["action"] for x in storage.history(db, self.key)], ["baseline"])
            self.assertTrue(reg.list_projects(True)[0]["archived"])

    def test_future_version_rejected(self):
        with self.create().connection() as db:
            db.execute("PRAGMA user_version=9")
        with self.assertRaises(ValueError):
            Registry(self.store)

    def test_crash_rolls_back_both_tables(self):
        reg = self.create()
        subprocess.run([sys.executable, "-c",
                        "import sqlite3,sys,os; db=sqlite3.connect(sys.argv[1]); "
                        "db.execute('UPDATE projects SET archived=1'); os._exit(0)",
                        str(reg.path)], check=True)
        recovered = Registry(self.store)
        self.assertEqual(len(recovered.list_projects()), 1)
        with recovered.connection() as db:
            self.assertEqual(len(storage.history(db, self.key)), 1)

    def test_backup_export_and_recovery(self):
        reg = self.create()
        reg.change("edit", self.key, {"name": "Beta"})
        reg.change("archive", self.key, {})
        backup, export = self.root / "safe.sqlite", self.root / "dump.json"
        with reg.connection() as db:
            storage.publish(db, backup)
            storage.publish(db, export, as_json=True)
        self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        self.assertEqual(export.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(json.loads(export.read_text())["changes"]), 3)
        dest = self.root / "restored"
        storage.recover(backup, dest)
        with self.assertRaises(FileExistsError):
            storage.recover(backup, dest)
        restored = Registry(dest)
        self.assertEqual(reg.list_projects(True), restored.list_projects(True))
        with restored.connection() as db:
            self.assertEqual([x["action"] for x in storage.history(db, self.key)],
                             ["create", "edit", "archive"])
            with self.assertRaises(FileExistsError):
                storage.publish(db, backup)

    def test_invalid_backup_cannot_create_catalog(self):
        bad = self.root / "bad"
        bad.touch(mode=0o600)
        bad.write_bytes(b"synthetic damaged backup")
        with self.assertRaises(sqlite3.DatabaseError):
            storage.recover(bad, self.store)
        self.assertFalse(self.store.exists())
