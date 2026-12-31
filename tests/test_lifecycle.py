import json
import subprocess
import sys
import unittest
from pathlib import Path

from acc.adapter import Attempt, Operation, Session, State
from acc.lifecycle import ControlledMock, rehearse

DEMO = Path(__file__).parent / "fixtures" / "lifecycle.json"


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO.read_bytes())

    def run_steps(self, *steps):
        self.data["steps"] = [dict(slot=n, action=a, **({"task": t[0]} if t else {}))
                              for n, a, *t in steps]
        return rehearse(json.dumps(self.data))

    def test_demo(self):
        report = rehearse(DEMO.read_bytes())
        self.assertEqual(report["mode"], "simulation")
        self.assertEqual([e["result"] for e in report["evidence"]],
                         ["started", "started", "launch_failed", "started", "child_active",
                          "paused", "reassigned", "stopped", "paused", "resumed", "finished", "stopped"])
        self.assertEqual(report["cleanup_pending"], [])
        self.assertTrue(all(m["session"] == "closed" for m in report["members"]))
        self.assertEqual(report["evidence"][6]["previous_task"], 3)
        self.assertEqual(report["evidence"][6]["task"], 4)

    def test_launch_failure_releases_session(self):
        self.data["steps"] = self.data["steps"][:3]
        report = rehearse(json.dumps(self.data))
        self.assertEqual(report["cleanup_pending"], [1, 2])
        child = report["members"][2]
        self.assertEqual((child["state"], child["session"], child["task"]), ("failed", "closed", None))

    def test_basic_refuses_control(self):
        self.data["basic"] = [1]
        r = self.run_steps((1, "start", 1), (1, "pause"), (1, "resume"), (1, "stop"),
                           (1, "reassign", 2), (1, "finish"))
        self.assertEqual(r["members"][0]["controls"], ["finish", "start"])
        for event in r["evidence"][1:-1]:
            self.assertEqual((event["result"], event["after"], event["task"]), ("unsupported", "running", 1))
        self.assertEqual(r["cleanup_pending"], [])

    def test_paused_parent(self):
        r = self.run_steps((1, "start", 1), (1, "pause"), (2, "start", 2), (1, "finish"))
        self.assertEqual(r["evidence"][2]["result"], "parent_inactive")
        self.assertEqual(r["evidence"][3]["result"], "requires_running")
        self.assertEqual(r["cleanup_pending"], [1])

    def test_paused_child_blocks_parent(self):
        r = self.run_steps((1, "start", 1), (2, "start", 2), (2, "pause"), (1, "stop"),
                           (1, "finish"), (1, "pause"))
        self.assertEqual([e["result"] for e in r["evidence"][3:]], ["child_active"]*3)

    def test_conflict_keeps_previous_task(self):
        r = self.run_steps((1, "start", 1), (2, "start", 1), (2, "start", 2),
                           (2, "pause"), (2, "reassign", 1))
        self.assertEqual(r["evidence"][1]["result"], "task_busy")
        self.assertEqual(r["evidence"][-1]["result"], "task_busy")
        self.assertEqual(r["members"][1]["task"], 2)
        self.assertEqual(r["members"][1]["state"], "paused")

    def test_restart_and_invalid_transitions(self):
        r = self.run_steps((1, "stop"), (1, "start", 1), (1, "start", 2), (1, "reassign", 3),
                           (1, "stop"), (1, "start", 2), (1, "finish"))
        self.assertEqual([e["result"] for e in r["evidence"]],
                         ["inactive", "started", "already_active", "requires_pause", "stopped", "started", "finished"])

    def test_suspended_adapter(self):
        client = ControlledMock()
        attempt = Attempt(Session("project_a", "agent_a", "session_a"), "issue_a", "task_a", "corr_a")
        client.open(attempt.session)
        client.start(Operation.SIMULATE, attempt)
        client.suspend(attempt, True)
        self.assertIsNone(client.poll(attempt))
        self.assertEqual(client.state, State.RUNNING)
        client.suspend(attempt, False)
        self.assertEqual(client.poll(attempt).phase, "finish")

    def test_invalid_steps(self):
        for step in ((True, "stop"), (0, "stop"), (4, "stop"), (1, "start"), (1, "start",True),
                     (1, "start", 0), (1, "stop", 3), (1, "execute"), (1, "start", 2**53)):
            with self.subTest(step=step), self.assertRaises(ValueError):
                self.run_steps(step)

    def test_no_live_profile(self):
        for basic in ("live", [True], [4], [1, 1]):
            self.data["basic"] = basic
            with self.assertRaises(ValueError):
                rehearse(json.dumps(self.data))
        with self.assertRaises(ValueError):
            rehearse('{"team":0, "team":0}')

    def test_replay_and_privacy(self):
        first = rehearse(DEMO.read_bytes())
        self.assertEqual(first, rehearse(DEMO.read_bytes()))
        for value in ("agent_dev", "project_demo", "agent_lead", "session_1", "task_2"):
            self.assertNotIn(value, json.dumps(first))

    def test_cli_invalid(self):
        r = subprocess.run([sys.executable, "-m", "acc.lifecycle"], input=b'{"private_input":1}',
                           capture_output=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(r.stdout, b"")
        self.assertNotIn(b"private_input", r.stderr)

    def test_report(self):
        from acc.lifecycle_report import render
        page = render(DEMO.read_bytes())
        for label in ("Avvio fallito", "Ruolo subordinato attivo", "Nessuna sessione aperta"):
            self.assertIn(label, page)
        self.assertNotIn("agent_dev", page)
        self.assertNotIn("<script", page)
        self.data["steps"] = self.data["steps"][:2]
        self.assertIn("Sessioni ancora aperte nei ruoli 1, 2", render(json.dumps(self.data)))
