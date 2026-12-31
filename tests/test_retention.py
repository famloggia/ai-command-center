import csv
import json
import sqlite3
import tempfile
import unittest
from contextlib import ExitStack, nullcontext
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from acc.bridge import DEMO
from acc.collector import resume
from acc.dashboard import dashboard
from acc.journal import journal, digest
from acc.retention import compact, export, preview
from acc.usage import record, summary, SOURCE
from scripts.telemetry import main


class RetentionTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.h = stack.enter_context(journal(self.root))
        self.db = self.h.db
        self.today = datetime.now(timezone.utc).date()
        self.old = (self.today - timedelta(days=4)).isoformat()
        self.session = DEMO.session
        self.values = dict(inputTokens=10, outputTokens=4, cachedInputTokens=8)

    def receipt(self, name, values=None, session=None, day=None):
        record(self.h, session or self.session, name, self.values if values is None else values)
        with self.db:
            self.db.execute("UPDATE token_dates_v1 SET day=? WHERE receipt=?",
                            (day or self.old, digest(SOURCE, name)))

    def events(self, grant=DEMO, confirm=True):
        self.h.reserve(grant)
        stream = self.h.collector(grant)
        stream.emit("start", "marker")
        stream.emit("stdout", "private text")
        with self.db:
            self.db.execute("UPDATE marker_events_v1 SET observed=? WHERE correlation=?",
                            (self.old + "T12:00:00+00:00", stream.key[1]))
        if confirm:
            self.h.advance(grant, "result")
            self.h.advance(grant, "confirmed")
        return stream

    def apply(self, days=3):
        plan = preview(self.h, days)
        return compact(self.h, days, "PURGE " + plan["revision"])

    def test_preview_expiry_and_consent(self):
        self.receipt("A")
        baseline = list(self.db.iterdump())
        plan = preview(self.h, 3)
        for consent in ("", "yes", "PURGE invalid"):
            with self.assertRaises(PermissionError):
                compact(self.h, 3, consent)
        self.assertEqual(list(self.db.iterdump()), baseline)
        self.receipt("B")
        with self.assertRaises(PermissionError):
            compact(self.h, 3, "PURGE " + plan["revision"])
        self.assertEqual(preview(self.h, 3)["receipts"], 2)

    def test_today_boundary_undated_and_scope(self):
        for days in (0, True, 36501, 1.5):
            with self.assertRaises(ValueError):
                preview(self.h, days)
        self.receipt("foreign", session=replace(self.session, session_id="session_other"))
        self.receipt("ancient")
        self.db.execute("DELETE FROM token_dates_v1 WHERE receipt=?", (digest(SOURCE, "ancient"),))
        self.db.commit()
        self.receipt("A")
        self.assertEqual(preview(self.h, 5)["receipts"], 0)
        self.assertEqual(self.apply(4)["receipts"], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM token_receipts_v1").fetchone(), (2,))
        self.assertEqual(dashboard(False, home=self.root)["undated"], 1)

    def test_reopen_complete_and_partial_coverage_and_no_replay(self):
        self.receipt("A")
        self.receipt("B", dict(outputTokens=6))
        self.receipt("C", dict(inputTokens=0, outputTokens=2), day=self.today.isoformat())
        before = summary(self.h, self.session.project_id)
        chart = dashboard(False, home=self.root)
        self.apply()
        self.assertEqual(preview(self.h, 3)["receipts"], 0)
        with journal(self.root) as reopened:
            self.assertEqual(summary(reopened, self.session.project_id, self.session), before)
            self.assertEqual(dashboard(False, home=self.root), chart)
            self.assertFalse(record(reopened, self.session, "A", self.values))
            with self.assertRaises(ValueError):
                record(reopened, self.session, "A", dict(inputTokens=99))
        self.receipt("D", dict(inputTokens=2**62))
        self.receipt("E", dict(inputTokens=2**62))
        self.apply()
        self.assertEqual(summary(self.h, self.session.project_id)["metrics"]["inputTokens"]["subtotal"],
                         2**63 + 10)

    def test_preserve_pending_and_mixed_age_streams(self):
        self.events()
        with self.db:
            self.db.execute("UPDATE marker_events_v1 SET observed=? WHERE position=2",
                            (self.today.isoformat() + "T00:00:00+00:00",))
        self.events(replace(DEMO, task_id="task_next", correlation_id="corr_next"), False)
        self.assertEqual(preview(self.h, 3)["events"], 0)
        self.assertEqual(len(resume(self.h, self.session)), 4)

    def test_event_replay_and_cursor_safety(self):
        stream = self.events()
        cursor = resume(self.h, self.session)[-1]["cursor"]
        self.assertEqual(self.apply()["events"], 2)
        self.assertEqual(resume(self.h, self.session), [])
        with self.assertRaises(PermissionError):
            stream.append(1, "start", "marker")
        with self.assertRaises(PermissionError):
            self.h.reserve(DEMO)
        new = replace(DEMO, task_id="task_next", correlation_id="corr_next")
        self.h.collector(new).emit("start", "marker")
        self.assertGreater(resume(self.h, self.session)[0]["cursor"], cursor)
        with self.assertRaises(ValueError):
            resume(self.h, self.session, cursor)

    def test_export_before_and_after(self):
        self.events()
        self.receipt("private-thread")
        self.receipt("B", dict(outputTokens=6))
        self.receipt("foreign", session=replace(self.session, project_id="project_other"))
        first = self.root / "before.json"
        with journal(self.root, readonly=True) as db:
            self.assertEqual(export(db, first), 1)
        self.apply()
        second = self.root / "after.json"
        export(self.h, second)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(second.stat().st_mode & 0o777, 0o600)
        row, = json.loads(second.read_text())
        self.assertEqual(row, dict(utc_day=self.old, events=2, receipts=2, inputTokens=10,
                                   inputTokens_known=1, outputTokens=10, outputTokens_known=2,
                                   cachedInputTokens=8, cachedInputTokens_known=1,
                                   cacheWriteInputTokens=None, cacheWriteInputTokens_known=0))
        path = self.root / "out.csv"
        export(self.h, path)
        with path.open() as src:
            csvrow, = csv.DictReader(src)
        self.assertEqual(csvrow, {k: "" if v is None else str(v) for k, v in row.items()})

    def test_refuse_overwrite_and_unsafe_destination(self):
        path = self.root / "out.csv"
        path.write_text("untouched")
        with self.assertRaises(FileExistsError):
            export(self.h, path)
        self.assertEqual(path.read_text(), "untouched")
        public = self.root / "shared"
        public.mkdir()
        public.chmod(0o755)
        with self.assertRaises(ValueError):
            export(self.h, public / "out.json")

    def test_rollback_after_delete(self):
        self.receipt("A")
        self.events()
        self.db.execute("""CREATE TRIGGER fail BEFORE DELETE ON marker_events_v1
                        BEGIN SELECT RAISE(ABORT, 'fixture'); END""")
        before = list(self.db.iterdump())
        with self.assertRaises(sqlite3.IntegrityError):
            self.apply()
        self.assertEqual(list(self.db.iterdump()), before)

    def test_cli_no_noninteractive_cleanup(self):
        self.receipt("A")
        with patch("scripts.telemetry.journal", return_value=nullcontext(self.h)) as opened, \
                patch("sys.argv", ["telemetry", "compact", "--keep-days", "3"]), \
                patch("sys.stdin.isatty", return_value=False), patch("builtins.print"):
            with self.assertRaises(SystemExit):
                main()
            opened.assert_called_once_with(readonly=True)
        self.assertEqual(preview(self.h, 3)["receipts"], 1)

    def test_interactive_cancel_then_confirm(self):
        self.receipt("A")
        plan = preview(self.h, 3)
        with patch("scripts.telemetry.journal", side_effect=lambda **kw: journal(self.root, **kw)), \
                patch("sys.argv", ["telemetry", "compact", "--keep-days", "3"]), \
                patch("sys.stdin.isatty", return_value=True), patch("builtins.print"):
            with patch("builtins.input", return_value="cancel"), self.assertRaises(SystemExit):
                main()
            self.assertEqual(preview(self.h, 3), plan)
            with patch("builtins.input", return_value="PURGE " + plan["revision"]):
                main()
        self.assertEqual(preview(self.h, 3)["receipts"], 0)
        self.assertEqual(summary(self.h, self.session.project_id)["receipts"], 1)

    def test_invalid_export_fields_never_reach_files(self):
        self.receipt("A", day="=private")
        path = self.root / "out.csv"
        with self.assertRaises(ValueError):
            export(self.h, path)
        self.assertFalse(path.exists())

    def test_no_commit_on_inconsistent_totals(self):
        self.receipt("A")
        before = list(self.db.iterdump())
        with patch("acc.retention._daily", side_effect=[{"fixture": 1}, {}]):
            with self.assertRaises(RuntimeError):
                self.apply()
        self.assertEqual(list(self.db.iterdump()), before)
