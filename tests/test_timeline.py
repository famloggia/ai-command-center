import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from acc import dispatch, timeline as t


class Timeline(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.fixture = Path(__file__).parent / "fixtures"
        self.batch = t.parse((self.fixture / "timeline.json").read_bytes())
        self.events = self.batch["events"]
        self.project = self.batch["project_id"]
        self.folder = self.root / self.project
        self.path = self.folder / "timeline.sqlite"
        self.call("new")

    def call(self, action="append"):
        return t.run(self.root, self.project, action, self.batch if action == "append" else None)

    def test_receipt(self):
        with closing(sqlite3.connect(":memory:")) as db:
            result = dispatch.apply(db, (self.fixture / "dispatch.json").read_bytes(), create=True)
        event = self.events[0]
        self.assertEqual(t.assignment(result["results"][0], 1, event["utc"]), event)
        with self.assertRaises(ValueError):
            t.assignment({"result": "stale"}, 1, event["utc"])

    def test_reopen_and_replay(self):
        self.assertEqual(self.call(), self.call())
        self.assertEqual(sum(self.call("summary").values()), 9)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.folder.stat().st_mode & 0o777, 0o700)

    def test_summary_exact_allowlist(self):
        self.assertEqual(self.call(), dict(dispatch=2, recommendation=1, decision=2,
                                           approval=1, blocked=1, failed=1, evidence=1))

    def test_atomic_conflict(self):
        before = self.call()
        self.events[:] = [dict(self.events[0], seq=10), dict(self.events[1], issue=42)]
        with self.assertRaises(ValueError):
            self.call()
        self.assertEqual(self.call("summary"), before)

    def test_invalid_batch(self):
        original = self.events[-1]
        for change in (dict(seq=11), dict(utc="2026-02-29T00:00:00Z"), dict(issue=True),
                       dict(slot=0), dict(kind="unexpected"), dict(detail="<script>"),
                       dict(revision=None), dict(payload="private")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.events[-1] = dict(original, **change)
                self.call()
        self.assertEqual(sum(self.call("summary").values()), 0)

    def test_wrong_project(self):
        self.batch["project_id"] = "project_other"
        with self.assertRaises(ValueError):
            self.call()
        with self.assertRaises(ValueError):
            t.run(self.root, "../project_demo", "summary")

    def test_private_view_and_order(self):
        self.events[0]["utc"] = self.events[2]["utc"]
        self.call()
        self.call("view")
        path = self.folder / "view-9.html"
        html = path.read_text()
        self.assertLess(html.index('data-kind="blocked"'), html.index('data-kind="dispatch"'))
        self.assertLess(html.index('data-kind="dispatch"'), html.index('data-kind="recommendation"'))
        self.assertIn("a"*40, html)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            self.call("view")
        self.assertEqual(path.read_text(), html)

    def test_no_overwrite(self):
        self.call()
        with self.assertRaises(FileExistsError):
            self.call("new")
        self.assertEqual(self.call("summary")["dispatch"], 2)

    def test_unsafe_permissions(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.call()

    def test_link_refused(self):
        alias = self.root / "project_other"
        alias.symlink_to(self.folder)
        with self.assertRaises(ValueError):
            t.run(self.root, alias.name, "summary")

    def test_corruption(self):
        self.call()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE stream SET last_seq=11")
        with self.assertRaises(ValueError):
            self.call("summary")

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            t.parse('{"events":[],"events":[]}')
