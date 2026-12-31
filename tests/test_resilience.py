"""Reproducible recovery evidence. Temporary synthetic catalogs only."""
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from acc import storage
from acc.registry import Registry
from scripts import check_resilience as drill


class ResilienceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_interrupted_migration(self):
        drill.migration_drill(self.root)

    def test_restart_and_isolated_restore(self):
        drill.catalog_drill(self.root)

    def test_network_failure_without_connection(self):
        with patch("socket.socket", side_effect=AssertionError("unexpected network")):
            drill.network_drill()

    def test_reopened_telemetry(self):
        drill.telemetry_drill(self.root)

    def test_no_external_input(self):
        result = subprocess.run([sys.executable, "-m", "scripts.check_resilience", "private-canary"],
                                capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(result.stdout)
        self.assertNotIn(b"private-canary", result.stderr)

    def test_allowlisted_evidence(self):
        report = drill.run()
        evidence = Path(__file__).resolve().parents[1] / "docs/evidence/048.json"
        self.assertEqual(report, json.loads(evidence.read_bytes()))
        self.assertEqual(report, dict(mode="synthetic", projects=2, crash="rolled_back",
                                     migration="rolled_back_then_replayed", network="partial_discarded",
                                     rejected=["truncated", "invalid_observation"], restore="exact",
                                     isolation="preserved", telemetry="scoped", retries=1, escalation="manual"))

    def test_failed_crash_injection_is_not_success(self):
        with patch("scripts.check_resilience.subprocess.run", return_value=subprocess.CompletedProcess([], 0)):
            with self.assertRaisesRegex(ValueError, "interruption not reached"):
                drill.interrupted(self.root)

    def test_damaged_observations_never_published(self):
        reg = drill.seed(self.root)
        with reg.connection() as db:
            raw, = db.execute("SELECT payload FROM observations WHERE project_id='project_a'").fetchone()
        data = json.loads(raw)
        for payload in ("{", "null", '{"items":null,' + raw[1:],
                        json.dumps(dict(data, release="x"*121)), b"{}",
                        json.dumps(dict(data, agents=True)), json.dumps(dict(data, roster=[])),
                        json.dumps(dict(data, observed="2026-01-02T00:00:00Z")),
                        json.dumps(dict(data, items=[dict(data["items"][0], id=0)]))):
            with self.subTest(payload=payload):
                with reg.connection() as db:
                    db.execute("UPDATE observations SET payload=? WHERE project_id='project_a'", (payload,))
                for name in ("backup.sqlite", "dump.json"):
                    dest = self.root / name
                    with self.assertRaises(ValueError), reg.connection() as db:
                        storage.publish(db, dest, as_json=name.endswith(".json"))
                    self.assertFalse(dest.exists())

    def test_restore_refuses_unrelated_target(self):
        reg = drill.seed(self.root)
        backup = self.root / "backup.sqlite"
        with reg.connection() as db:
            storage.publish(db, backup)
        target = self.root / "other"
        target.mkdir()
        marker = target / "keep"
        marker.write_text("unchanged")
        with self.assertRaises(FileExistsError):
            storage.recover(backup, target)
        self.assertEqual(list(target.iterdir()), [marker])
        self.assertEqual(marker.read_text(), "unchanged")

    def test_legacy_padding_preserved_through_restore(self):
        reg = drill.seed(self.root)
        with reg.connection() as db:
            raw, = db.execute("SELECT payload FROM observations WHERE project_id='project_a'").fetchone()
            payload = raw.replace('"R1"', '"R1 "')
            db.execute("UPDATE observations SET payload=? WHERE project_id='project_a'", (payload,))
        backup = self.root / "copy.sqlite"
        with reg.connection() as db:
            storage.publish(db, backup)
        target = self.root / "restored"
        storage.recover(backup, target)
        self.assertEqual(drill.snapshot(Registry(target)), drill.snapshot(reg))
        with closing(sqlite3.connect(target / "projects.sqlite")) as db:
            self.assertEqual(db.execute("SELECT payload FROM observations WHERE project_id='project_a'").fetchone(),
                             (payload,))

    def test_legacy_padding_cannot_hide_broken_items(self):
        bad = dict(release="R1 ", observed="2026-01-01T00:00:00Z", agents=1,
                   items=[dict(release="R1 ", eligible=True, id=1, parent=2)])
        with self.assertRaises(ValueError):
            storage.validate_observation(bad)
