import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from acc.dispatch import apply
from scripts.check_recovery import demo, observation, scenario

SHA = "a" * 40


class Recovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "job.sqlite"
        with closing(sqlite3.connect(self.path)) as db:
            self.job = apply(db, json.dumps(scenario()), create=True)["pending"]

    def send(self, *events):
        with closing(sqlite3.connect(self.path)) as db:
            return apply(db, json.dumps(dict(events=events)))

    def check(self, event, result, state=None):
        report = self.send(event)
        receipt, = report["results"]
        self.assertEqual(receipt["result"], result)
        self.assertEqual(report["states"][1], state or result)
        self.assertEqual(report["states"][2], "dependencies")
        self.assertFalse(report["activation_authorized"])
        return receipt

    def test_demo(self):
        rows = demo(self.path.with_name("demo.sqlite"))
        self.assertEqual([r["result"] for r in rows],
                         ["hold", "hold", "retry", "duplicate", "stale", "manual", "manual"])

    def test_timeout_boundary(self):
        fresh = observation(self.job, 2, 29, "active", worker="present")
        self.assertFalse(self.check(fresh, "active")["stale_heartbeat"])
        stale = observation(self.job, 3, 30, "active", worker="present")
        self.assertTrue(self.check(stale, "hold")["stale_heartbeat"])
        self.check(dict(action="dispatch", seq=4), "hold")
        self.check(observation(self.job, 5, 31, "active", heartbeat=31, worker="present"), "active")

    def test_lost_and_unknown(self):
        receipt = self.check(observation(self.job, 2, 1, "active"), "hold")
        self.assertTrue(receipt["lost"])
        self.assertFalse(receipt["stale_heartbeat"])
        self.check(observation(self.job, 3, 2, "unknown", heartbeat=None), "hold")
        self.check(observation(self.job, 4, 3, source=None), "hold")
        self.assertEqual(self.send()["pending"], self.job)

    def test_control_and_pressure(self):
        for seq, control in enumerate(("paused", "stopped", "unknown"), 2):
            event = observation(self.job, seq, seq)
            event["source"]["control"] = control
            self.check(event, "hold")
        self.send(dict(seq=5, action="pressure", enabled=True))
        self.check(observation(self.job, 6, 6), "hold")
        self.send(dict(seq=7, action="pressure", enabled=False))
        self.assertEqual(self.send()["pending"], self.job)
        self.check(observation(self.job, 8, 8), "retry", "active")

    def test_single_retry_and_late_receipt(self):
        failure = observation(self.job, 2, 30)
        retry = self.check(failure, "retry", "active")["assignment"]
        self.assertEqual(retry["attempt"], 2)
        self.check(failure, "duplicate", "active")
        self.check(observation(self.job, 3, 31, output="partial"), "stale", "active")
        job = self.send()["pending"]
        self.assertEqual(job["correlation"], retry["correlation"])
        self.assertNotEqual(job, self.job)
        self.assertEqual(self.check(observation(job, 4, 60), "manual")["reason"], "exhausted")
        self.check(observation(job, 5, 61), "manual")

    def test_racing_replay(self):
        event = observation(self.job, 2, 30)
        with ThreadPoolExecutor(max_workers=2) as pool:
            reports = list(pool.map(self.send, [event, event]))
        self.assertEqual(reports[0]["pending"], reports[1]["pending"])
        self.assertCountEqual([r["results"][0]["result"] for r in reports], ["retry", "duplicate"])

    def test_partial_is_sticky(self):
        self.assertTrue(self.check(observation(self.job, 2, 1, output="partial"), "manual")["partial"])
        self.check(observation(self.job, 3, 2), "manual")
        self.check(dict(seq=4, action="dispatch"), "manual")

    def test_partial_source(self):
        self.assertTrue(self.check(observation(self.job, 2, 1, "partial"), "manual")["partial"])

    def test_wrong_project(self):
        event = observation(self.job, 2, 20)
        event["source"]["project_id"] = "project_other"
        self.assertEqual(self.check(event, "manual")["reason"], "binding")

    def test_no_blind_finish_or_retry(self):
        for action in ("finish", "fail"):
            with self.assertRaises(ValueError):
                self.send(dict(seq=2, action=action, **self.job,
                               **({"revision": SHA} if action == "finish" else {})))
        self.assertEqual(self.send()["next_seq"], 2)

    def test_closed_not_done(self):
        event = observation(self.job, 2, 20)
        event["source"].update(state="DONE", closed=True)
        self.check(event, "manual")
        self.check(dict(seq=3, action="accept", revision=SHA, **self.job), "stale", "manual")

    def test_recovered_result_requires_acceptance(self):
        event = observation(self.job, 2, 34, "complete")
        event["source"].update(state="VERIFY", revision=SHA)
        self.check(event, "verify", "VERIFY")
        self.assertIsNone(self.send()["pending"])
        accept = dict(seq=3, action="accept", revision="b"*40, **self.job)
        self.check(accept, "stale", "VERIFY")
        self.assertEqual(self.send(dict(accept, seq=4, revision=SHA))["states"][1], "DONE")

    def test_mismatched_revision(self):
        event = observation(self.job, 2, 2, "complete", output="complete", revision=SHA)
        event["source"]["revision"] = "b"*40
        self.check(event, "manual")

    def test_clock_and_snapshot(self):
        event = observation(self.job, 2, 20)
        event["source"]["read_at"] = 19
        self.check(event, "hold")
        self.check(observation(self.job, 3, 20), "manual")

    def test_invalid_is_atomic(self):
        event = observation(self.job, 2, 20)
        for change in (dict(heartbeat=22), dict(issue=True), dict(payload="private")):
            with self.assertRaises(ValueError):
                self.send(event, dict(event, seq=3, **change))
        self.assertEqual(self.send()["pending"], self.job)

    def test_present_cannot_restart(self):
        self.check(observation(self.job, 2, 34, worker="present"), "manual")
