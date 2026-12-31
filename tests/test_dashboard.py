import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from acc.bridge import DEMO
from acc.dashboard import dashboard
from acc.journal import digest, journal
from acc.usage import SOURCE, record, summary


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.now = datetime(2026, 1, 3, tzinfo=timezone.utc)

    def local(self, **kw):
        return dashboard(False, home=self.root, now=self.now, **kw)

    def test_missing_history_no_write_or_sample(self):
        with patch("acc.dashboard.sample", side_effect=AssertionError):
            data = self.local()
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertIsNone(data["worker"])
        self.assertIsNone(data["measured"]["total"])
        self.assertEqual(data["measured"]["count"], 0)

    def test_resources_opt_in(self):
        with patch("acc.dashboard.sample", return_value={"cpu_percent": None}) as probe:
            self.assertEqual(self.local(resources=True)["worker"], {"cpu_percent": None})
            probe.assert_called_once_with()

    def test_demo_filters_estimates_and_trends(self):
        with patch("acc.dashboard.journal", side_effect=AssertionError), \
                patch("acc.dashboard.sample", side_effect=AssertionError):
            both = dashboard(True, now=self.now)
            a = dashboard(True, "Aurora", now=self.now)
            b = dashboard(True, "Beacon", now=self.now)
            self.assertGreater(b["estimated"]["count"], 0)
            self.assertEqual(int(both["measured"]["total"]),
                             int(a["measured"]["total"]) + int(b["measured"]["total"]))
            self.assertEqual(both["estimated"], b["estimated"])
            parts = [dashboard(True, "Aurora", name, now=self.now) for name in ("Sviluppo", "Verifica")]
            self.assertEqual(sum(int(p["measured"]["total"]) for p in parts), int(a["measured"]["total"]))
            self.assertEqual(both["trend"][-7:], dashboard(True, period="7", now=self.now)["trend"])
            self.assertEqual(sum(int(d["total"]) for d in both["trend"]), int(both["measured"]["total"]))

    def test_bad_scope(self):
        for args in [(True, "Aurora", "Integrazione"), (True, "", "Verifica"),
                     (False, "Beacon"), (True, "", "", "1")]:
            with self.assertRaises(ValueError):
                dashboard(*args)

    def test_time_boundaries_cache_and_replay(self):
        with journal(self.root) as db:
            total = dict(inputTokens=10, outputTokens=4, cachedInputTokens=8, cacheWriteInputTokens=1)
            for day in ("2025-12-27", "2025-12-28", "2026-01-03", "2026-01-04"):
                record(db, DEMO.session, day, total)
                with db.db:
                    db.db.execute("UPDATE token_dates_v1 SET day=? WHERE receipt=?", (day, digest(SOURCE, day)))
                self.assertFalse(record(db, DEMO.session, day, total))
        data = self.local(period="7")
        self.assertEqual(data["measured"]["total"], "28")
        self.assertEqual(data["measured"]["metrics"][2]["subtotal"], "16")
        self.assertEqual(data["trend"][0]["total"], "14")
        self.assertIsNone(data["trend"][1]["total"])
        self.assertEqual(data["trend"][-1]["total"], "14")
        self.assertEqual(self.local()["measured"]["total"], "42")

    def test_legacy_replay_has_no_invented_date(self):
        with journal(self.root) as db:
            record(db, DEMO.session, "old", dict(inputTokens=5))
            db.db.execute("DROP TABLE token_dates_v1")
            self.assertEqual(self.local()["undated"], 1)
            self.assertFalse(record(db, DEMO.session, "old", dict(inputTokens=5)))
            record(db, DEMO.session, "new", dict(inputTokens=0, outputTokens=0))
            self.assertEqual(summary(db, DEMO.session.project_id)["receipts"], 2)
        data = dashboard(False, home=self.root)
        self.assertEqual(data["undated"], 1)
        self.assertEqual(data["measured"]["total"], "0")
        self.assertEqual(data["measured"]["count"], 1)

    def test_incomplete_and_exact_large_numbers(self):
        with journal(self.root) as db:
            for key in ("first", "second"):
                record(db, DEMO.session, key, dict(outputTokens=2**62))
        data = dashboard(False, home=self.root)["measured"]
        self.assertIsNone(data["total"])
        self.assertEqual(data["metrics"][1]["subtotal"], str(2**63))
        self.assertIsNone(data["metrics"][0]["subtotal"])

    def test_foreign_sessions_and_identifiers_excluded(self):
        with journal(self.root) as db:
            for i, session in enumerate((DEMO.session, replace(DEMO.session, session_id="session_other"),
                                         replace(DEMO.session, project_id="project_other"))):
                record(db, session, "private" + str(i), dict(outputTokens=4, inputTokens=1))
        data = dashboard(False, home=self.root)
        self.assertEqual(data["measured"]["total"], "5")
        for raw in ("private", "project_demo", "agent_demo", "session_demo"):
            self.assertNotIn(raw, json.dumps(data))
