import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from acc.dispatch import apply

FIXTURE = Path(__file__).parent / "fixtures" / "dispatch.json"
SHA = "a" * 40


def event(seq, action="dispatch", **kwargs):
    return dict(seq=seq, action=action, **kwargs)


def response(seq, job, action="finish", sha=SHA):
    return event(seq, action, **job, **({} if action == "fail" else {"revision": sha}))


class DispatchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "state.sqlite"
        self.data = json.loads(FIXTURE.read_bytes())
        self.plan = self.data["plan"]
        self.tasks = self.plan["tasks"]

    def start(self):
        with closing(sqlite3.connect(self.path)) as db:
            return apply(db, json.dumps(self.data), create=True)

    def send(self, *events):
        with closing(sqlite3.connect(self.path)) as db:
            return apply(db, json.dumps(dict(events=events)))

    def test_scoped_assignment(self):
        report = self.start()
        self.assertEqual(report["states"], {1: "active", 2: "dependencies", 3: "unauthorized", 4: "unsupported"})
        self.assertEqual(report["pending"]["slot"], 2)
        self.assertFalse(report["activation_authorized"])
        self.assertNotIn("agent_dev", json.dumps(report))

    def test_recover_active_and_verification(self):
        job = self.start()["pending"]
        self.assertEqual(self.send()["pending"], job)
        self.assertEqual(self.send(event(1))["results"][0]["result"], "duplicate")
        self.assertEqual(self.send(event(2))["pending"], job)
        report = self.send(response(3, job), event(4))
        self.assertIsNone(report["pending"])
        self.assertEqual(report["states"][1], "VERIFY")
        self.assertEqual(self.send()["verification"][0]["revision"], SHA)
        self.assertEqual(self.send(response(5, job, "accept", "b"*40))["results"][0]["result"], "stale")
        report = self.send(response(6, job, "accept"), event(7))
        self.assertEqual(report["states"][1], "DONE")
        self.assertEqual(report["pending"]["issue"], 2)
        self.assertNotEqual(report["pending"]["correlation"], job["correlation"])

    def test_retry_only_after_confirmed_failure(self):
        job = self.start()["pending"]
        self.send(response(2, job, "fail"))
        self.assertEqual(self.send()["states"][1], "queued")
        retry = self.send(event(3))["pending"]
        self.assertNotEqual(job, retry)
        self.assertEqual(self.send(response(4, job))["pending"], retry)
        report = self.send(response(5, retry, "fail"), event(6))
        self.assertEqual(report["states"][1], "failed")
        self.assertEqual(report["states"][2], "dependencies")

    def test_wrong_binding(self):
        job = self.start()["pending"]
        for seq, change in enumerate((dict(slot=1), dict(issue=2), dict(correlation="corr_other")), 2):
            report = self.send(response(seq, dict(job, **change)))
            self.assertEqual(report["pending"], job)
            self.assertEqual(report["results"][0]["result"], "stale")

    def test_duplicate_writers(self):
        self.data["events"] = []
        self.start()
        with ThreadPoolExecutor(max_workers=2) as pool:
            reports = list(pool.map(self.send, [event(1), event(1)]))
        self.assertEqual(sorted(r["results"][0]["result"] for r in reports), ["assigned", "duplicate"])
        self.assertEqual(reports[0]["pending"], reports[1]["pending"])

    def test_atomic_gap_and_changed_event(self):
        job = self.start()["pending"]
        with self.assertRaises(ValueError):
            self.send(response(2, job), event(4))
        with self.assertRaises(ValueError):
            self.send(event(1, "pressure", enabled=True))
        self.assertEqual(self.send()["pending"], job)
        self.assertEqual(self.send()["next_seq"], 2)

    def test_recovery_under_pressure(self):
        self.data["events"] = [event(1, "pressure", enabled=True), event(2)]
        self.assertIsNone(self.start()["pending"])
        self.assertIsNone(self.send(event(3))["pending"])
        self.assertEqual(self.send(event(4, "pressure", enabled=False), event(5))["pending"]["issue"], 1)

    def test_dependency_graph(self):
        for deps in ([2], [99], [True], [3, 3]):
            self.tasks[0]["depends"] = deps
            with self.assertRaises(ValueError):
                self.start()

    def test_existing_acceptance_and_hold(self):
        self.tasks[0].update(state="DONE", closed=True, accepted_revision=SHA)
        self.tasks[2]["state"] = "BLOCKED"
        result = self.start()
        self.assertEqual(result["pending"]["issue"], 2)
        self.assertEqual(result["states"][3], "workflow_hold")

    def test_bad_workflow(self):
        for closed in (False, True):
            self.tasks[0].update(state="DONE", closed=closed)
            with self.assertRaises(ValueError):
                self.start()

    def test_ambiguous_grants(self):
        self.plan["grants"] *= 2
        with self.assertRaises(ValueError):
            self.start()

    def test_role_mismatch(self):
        self.plan["grants"][0]["slot"] = 1
        self.assertEqual(self.start()["states"][1], "unsupported")

    def test_project_and_limit(self):
        self.plan["project_id"] = "project_other"
        with self.assertRaises(ValueError):
            self.start()
        self.plan["project_id"] = self.plan["team"]["project_id"]
        self.plan["limits"]["concurrency"] = 2
        with self.assertRaises(ValueError):
            self.start()

    def test_reject_modification(self):
        self.start()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE events SET receipt='{}'")
            db.commit()
        with self.assertRaises(ValueError):
            self.send()

    def test_invalid_input(self):
        self.start()
        for row in (event(True), event(2, "execute"), event(2, command="no"), event(2.0)):
            with self.assertRaises(ValueError):
                self.send(row)
        with closing(sqlite3.connect(self.path)) as db, self.assertRaises(ValueError):
            apply(db, '{"events":[],"events":[]}')

    def test_incomplete_journal(self):
        self.start()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE scenario SET last_seq=2")
            db.commit()
        with self.assertRaisesRegex(ValueError, "incomplete log"):
            self.send(event(2))

    def test_capacity_and_priority(self):
        self.plan["limits"]["capacity"] = 1
        self.tasks[1].update(depends=[], priority=0)
        first = self.start()
        self.assertEqual(first["pending"]["issue"], 2)
        self.assertEqual(first["states"][1], "ready")
        self.assertEqual(self.send(response(2, first["pending"]), event(3))["pending"]["issue"], 1)

    def test_resource_limit(self):
        self.tasks[0]["mib"] = 1025
        report = self.start()
        self.assertEqual(report["states"][1], "ineligible")
        self.assertIsNone(report["pending"])

    def test_queued_recovery(self):
        self.tasks[1]["depends"] = []
        first = self.start()
        self.assertEqual(self.send()["states"][2], "queued")
        self.send(response(2, first["pending"]))
        self.assertEqual(self.send(event(3))["pending"]["issue"], 2)
