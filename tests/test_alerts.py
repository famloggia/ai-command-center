import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from acc.alerts import usage_alerts, worker_alerts
from acc.bridge import DEMO
from acc.dashboard import dashboard
from acc.journal import journal
from acc.usage import record
from acc.retention import compact, preview
from scripts.check_alerts import verify_usage, verify_worker


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
        self.worker = dict(observed=self.now.isoformat(), active_processes=1, cpu_percent=89.9,
                           rss_bytes=512*2**20 - 1, disk_free_bytes=11, disk_total_bytes=100)

    def alerts(self, **changes):
        return worker_alerts(dict(self.worker, **changes), self.now)

    def test_exact_thresholds_and_disabled(self):
        self.assertEqual(worker_alerts(None, self.now), [])
        self.assertEqual(self.alerts(), [])
        alerts = self.alerts(cpu_percent=90, rss_bytes=512*2**20, disk_free_bytes=10)
        self.assertEqual(len(alerts), 3)
        self.assertIn("90%", alerts[0])
        self.assertIn("512 MiB", alerts[1])
        self.assertIn("10%", alerts[2])

    def test_missing_is_distinct_from_zero(self):
        self.assertEqual(self.alerts(cpu_percent=0, rss_bytes=0), [])
        self.assertIn("disco", self.alerts(disk_free_bytes=0)[0])
        messages = self.alerts(cpu_percent=None, rss_bytes=None, disk_free_bytes=None)
        self.assertEqual(len(messages), 3)
        self.assertTrue(all("non disponibile" in m for m in messages))

    def test_invalid_and_stopped(self):
        self.assertEqual(len(self.alerts(cpu_percent=float("nan"), rss_bytes=-1, disk_total_bytes=0)), 3)
        self.assertIn("terminato", self.alerts(active_processes=0, cpu_percent=None)[0])
        self.assertIn("non disponibile", self.alerts(active_processes=False)[0])

    def test_stale_data_suppresses_current_pressure(self):
        for age in (60, 120):
            alerts = self.alerts(observed=(self.now - timedelta(seconds=age)).isoformat(), cpu_percent=99)
            self.assertEqual(len(alerts), 1)
            self.assertIn("scaduta", alerts[0])
        self.assertEqual(self.alerts(observed=(self.now - timedelta(seconds=59)).isoformat()), [])

    def test_missing_and_future_time(self):
        for stamp in (None, "private", "2026-01-01", (self.now + timedelta(seconds=1)).isoformat()):
            self.assertIn("non valido", self.alerts(observed=stamp)[0])

    def usage(self, values):
        trend = [dict(count=int(v is not None), total=None if v is None else str(v)) for v in values]
        return usage_alerts(dict(count=len(values), total="1"), trend, 0)

    def test_stale_receipts_by_utc_day(self):
        self.assertIn("ieri", self.usage([10, None, None])[0])
        self.assertEqual(self.usage([10, None]), [])

    def test_spike_requires_complete_baseline(self):
        self.assertEqual(self.usage([10, 11, None, 100]), [])
        self.assertEqual(self.usage([0, 0, 0, 100]), [])
        self.assertEqual(self.usage([9, 10, 11, 12, 20]), [])
        self.assertIn("mediana", self.usage([9, 10, 11, 12, 21])[0])
        huge = 2**62
        self.assertEqual(self.usage([huge]*3 + [2*huge-1]), [])
        self.assertIn("mediana", self.usage([huge]*3 + [2*huge])[0])

    def test_dated_receipts_and_partial_coverage(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            self.assertFalse(verify_usage(home))
            self.assertIn("Nessuna misura", dashboard(False, home=home)["alerts"][0])
            with journal(home) as db:
                record(db, DEMO.session, "fixture", dict(inputTokens=10, outputTokens=4, cachedInputTokens=8))
                self.assertTrue(verify_usage(home))
                record(db, DEMO.session, "second", dict(outputTokens=6))
            self.assertTrue(verify_usage(home))
            self.assertIn("incompleto", dashboard(False, home=home)["alerts"][0])
            with patch("scripts.check_alerts.dashboard", wraps=dashboard) as read:
                page = dashboard(False, home=home, period="30")
                page["measured"]["total"] = "0"
                read.return_value = page
                with self.assertRaises(ValueError):
                    verify_usage(home)

    def test_dashboard_scoped_and_no_quota_or_estimate_as_measurement(self):
        with tempfile.TemporaryDirectory() as root, patch("acc.dashboard.sample", return_value=self.worker):
            page = dashboard(False, home=Path(root), now=self.now, resources=True)
            self.assertEqual(page["worker_alerts"], [])
            self.assertIn("Nessuna misura", page["alerts"][0])
        demo = dashboard(True, "Beacon", now=self.now)
        self.assertGreater(demo["estimated"]["count"], 0)
        self.assertNotIn("quota", json.dumps(demo).lower())

    def test_compare_archived_and_recent_receipts(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root)
            with journal(home) as db:
                record(db, DEMO.session, "old", dict(inputTokens=8, outputTokens=5))
                with db.db:
                    db.db.execute("UPDATE token_dates_v1 SET day=date('now','-7 days')")
                plan = preview(db, 3)
                compact(db, 3, "PURGE " + plan["revision"])
                record(db, DEMO.session, "recent", dict(inputTokens=3, outputTokens=1))
            self.assertTrue(verify_usage(home))

    def test_worker_mismatch_detected(self):
        from acc.resources import sample

        def changed():
            row = sample()
            row["rss_bytes"] = -1
            return row

        with patch("scripts.check_alerts.resources.sample", side_effect=changed):
            with self.assertRaises(ValueError):
                verify_worker()
