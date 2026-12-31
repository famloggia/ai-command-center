import json
import random
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

from acc.scheduler import Queue, replay

DEMO = Path(__file__).parent / "fixtures" / "scheduler.json"
LIMITS = dict(concurrency=2, cpu=4, mib=1024, capacity=8, projects=[1, 2])


def submit(n, project=1, priority=1, cpu=1, mib=256):
    return dict(action="submit", job=n, project=project, priority=priority, cpu=cpu, mib=mib)


def end(n, attempt=1, action="finish"):
    return dict(action=action, job=n, attempt=attempt)


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.q = Queue(LIMITS)

    def test_replay(self):
        report = replay(DEMO.read_bytes())
        self.assertEqual(report, replay(DEMO.read_bytes()))
        self.assertFalse(report["activation_authorized"])
        self.assertEqual(report["peak"], 1)
        self.assertEqual(report["waiting"] + report["active"], [])
        self.assertEqual(report["closed"], dict.fromkeys(range(1, 5), "finished"))
        self.assertEqual([j["job"] for e in report["history"] for j in e["started"]], [2, 3, 2, 4, 1])

    def test_priority_fifo(self):
        for n in (3, 1, 2):
            self.q.step(submit(n, priority=0 if n == 2 else 1))
        self.assertEqual(self.q.dispatch()[0], "project_limit")
        self.assertEqual(list(self.q.running), [2])
        self.q.step(end(2))
        self.q.dispatch()
        self.assertEqual(list(self.q.running), [3])

    def test_alternating_projects(self):
        q = Queue(dict(LIMITS, concurrency=1))
        for n in range(1, 7):
            q.step(submit(n, 1 if n < 4 else 2, 0 if n < 4 else 3))
        for n in (1, 4, 2, 5, 3, 6):
            q.dispatch()
            self.assertEqual(list(q.running), [n])
            q.step(end(n))

    def test_aging(self):
        self.q.step(submit(1, priority=3))
        for n in range(2, 8):
            self.q.step(submit(n, priority=0))
            self.q.dispatch()
            self.q.step(end(n))
        self.q.step(submit(8, priority=0))
        self.q.dispatch()
        self.assertIn(1, self.q.running)

    def test_capacity_includes_retry(self):
        q = Queue(dict(LIMITS, capacity=1))
        q.step(submit(1))
        q.dispatch()
        self.assertEqual(q.step(submit(2))["result"], "backpressure")
        q.step(end(1, action="fail"))
        self.assertEqual(q.step(submit(2))["result"], "backpressure")
        q.dispatch()
        self.assertEqual(q.step(end(1))["result"], "stale")
        self.assertEqual(q.step(end(1, 2, "fail"))["result"], "failed")
        self.assertEqual(q.step(submit(2))["result"], "queued")

    def test_duplicates(self):
        self.q.step(submit(1))
        for action in (None, dict(action="dispatch"), end(1)):
            if action:
                self.q.step(action)
            self.assertEqual(self.q.step(submit(1, 2))["result"], "duplicate")

    def test_resource_reservation(self):
        for cpu, mib in ((4, 256), (1, 1024)):
            q = Queue(dict(LIMITS, projects=[1, 1, 1]))
            q.step(submit(1))
            q.dispatch()
            q.step(submit(2, 2, 0, cpu, mib))
            q.step(submit(3, 3))
            self.assertEqual(q.dispatch(), ("resources", []))
            q.step(end(1))
            q.dispatch()
            self.assertEqual(list(q.running), [2])

    def test_pause_resume(self):
        self.q.step(submit(1))
        self.q.dispatch()
        self.q.step(submit(2, 2))
        self.q.step(dict(action="pressure", enabled=True))
        self.assertEqual(self.q.step(submit(3))["result"], "backpressure")
        self.assertEqual(self.q.dispatch(), ("pressure", []))
        self.assertEqual(self.q.step(end(1))["active"], 0)
        self.q.step(dict(action="pressure", enabled=False))
        self.q.dispatch()
        self.assertEqual(list(self.q.running), [2])

    def test_ineligible(self):
        q = Queue(dict(LIMITS, projects=[0, 1]))
        for job in (submit(1), submit(2, 2, cpu=5), submit(3, 2, mib=1025)):
            self.assertEqual(q.step(job)["result"], "ineligible")
        self.assertFalse(q.waiting)

    def test_invalid_inputs(self):
        for event in (submit(True), submit(1, 3), submit(1, priority=4), submit(1, cpu=0),
                      dict(action="dispatch", command="invalid"), dict(action="pressure", enabled=1),
                      dict(action="execute"), end(1, False)):
            with self.assertRaises(ValueError):
                self.q.step(event)
        for key in ("cpu", "mib", "concurrency", "capacity"):
            for value in (None, False, 0, -1):
                with self.assertRaises(ValueError):
                    Queue(dict(LIMITS, **{key: value}))
        with self.assertRaises(ValueError):
            replay('{"limits":0,"limits":1}')

    def test_contention_and_drain(self):
        rng = random.Random(41)
        for limit in (1, 2, 4):
            q = Queue(dict(LIMITS, concurrency=limit, projects=[1, 2, 2]))
            accepted = set()
            for n in range(1, 501):
                if q.running and rng.randrange(3):
                    j = rng.choice(list(q.running.values()))
                    q.step(end(j.number, j.attempt, rng.choice(["finish", "fail"])))
                event = submit(n, rng.randint(1, 3), rng.randrange(4), rng.randint(1, 4), rng.randint(1, 1024))
                if q.step(event)["result"] == "queued":
                    accepted.add(n)
                q.dispatch()
                self.assertLessEqual(len(q.running), limit)
                self.assertLessEqual(len(q.running) + len(q.waiting), q.capacity)
                self.assertLessEqual(q.usage()["cpu"], q.cpu)
                self.assertLessEqual(q.usage()["mib"], q.mib)
                for project, size in Counter(j.project for j in q.running.values()).items():
                    self.assertLessEqual(size, q.limits[project - 1])
            while q.waiting or q.running:
                q.dispatch()
                self.assertTrue(q.running)
                for j in list(q.running.values()):
                    q.step(end(j.number, j.attempt))
            self.assertEqual(set(q.closed), accepted)

    def test_private_cli_error(self):
        result = subprocess.run([sys.executable, "-m", "acc.scheduler"],
                                input=b'{"private_input":true}', capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"private_input", result.stderr)

    def test_report(self):
        from acc.scheduler_report import render
        page = render(DEMO.read_bytes())
        for label in ("Completati<b>4", "Picco simultaneo<b>1 / 1", "P1 · 2 (#2)",
                      "Risposta tardiva ignorata", "Rinviato al mittente"):
            self.assertIn(label, page)
        self.assertNotIn("<script", page)
