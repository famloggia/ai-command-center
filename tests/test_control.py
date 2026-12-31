import json
import subprocess
import sys
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from acc.control import Controls, Receipt, Request, Status, run

DEMO = Path(__file__).parent / "fixtures" / "control.json"


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.c = Controls()
        self.addCleanup(self.c.__exit__)

    def command(self, action, target="agent", owner=False):
        request = self.c.request(target, action, owner=owner)
        if request["result"] == "requested":
            return self.c.collect(request["number"])
        return request

    def test_request_requires_receipt(self):
        request = self.c.request("project", "pause")
        self.assertEqual(request["result"], "requested")
        self.assertEqual(request["last_confirmed"]["project"], "running")
        self.assertFalse(request["dispatch_open"])
        self.assertEqual(self.command("step")["result"], "busy")
        self.assertEqual(self.c.collect(request["number"])["effective"], "paused")
        with self.assertRaises(ValueError):
            self.c.collect(request["number"])

    def test_overlapping_holds(self):
        self.command("pause", "project")
        self.command("pause")
        partial = self.command("resume", "project", True)
        self.assertEqual(partial["effective"], "paused")
        self.assertFalse(partial["dispatch_open"])
        self.assertEqual(self.command("step")["result"], "held")
        self.assertTrue(self.command("resume", owner=True)["dispatch_open"])
        self.assertEqual(self.command("step")["last_confirmed"]["progress"], 1)

    def test_restart_preserves_checkpoint(self):
        self.command("step")
        old = self.c._worker.attempt
        self.assertEqual(self.command("stop")["effective"], "stopped")
        self.assertEqual(self.command("resume", owner=True)["result"], "refused")
        self.assertEqual(self.command("restart")["result"], "approval_required")
        report = self.command("restart", owner=True)
        self.assertNotEqual(self.c._worker.attempt, old)
        self.assertEqual(report["effective"], "paused")
        self.assertEqual(report["last_confirmed"]["generation"], 2)
        self.assertFalse(report["dispatch_open"])
        self.assertEqual(self.command("step")["last_confirmed"]["progress"], 1)
        self.command("resume", owner=True)
        self.assertEqual(self.command("step")["last_confirmed"]["progress"], 2)

    def test_two_stops(self):
        self.command("stop", "project")
        self.command("stop")
        self.assertEqual(self.command("restart", owner=True)["effective"], "stopped")
        self.assertEqual(self.command("resume", owner=True)["result"], "refused")
        self.assertEqual(self.command("restart", "project", True)["effective"], "paused")
        self.assertFalse(self.command("resume", "project", True)["dispatch_open"])
        self.assertTrue(self.command("resume", owner=True)["dispatch_open"])

    def test_owner_approval_is_explicit(self):
        self.command("pause")
        for value in (1, "yes", None, False):
            self.assertEqual(self.command("resume", owner=value)["result"], "approval_required")

    def test_timeout_and_late_receipt(self):
        gate = Event()
        worker = self.c._worker.handle

        def delayed(req):
            gate.wait(2)
            return worker(req)

        with patch.object(self.c._worker, "handle", delayed):
            req = self.c.request("agent", "stop")
            try:
                view = self.c.collect(req["number"], timeout=0)
                self.assertEqual(view["effective"], "unknown")
                self.assertFalse(view["dispatch_open"])
                self.assertEqual(self.command("restart", owner=True)["result"], "busy")
            finally:
                gate.set()
            self.assertEqual(self.c.collect(req["number"])["effective"], "stopped")

    def test_stop_overrides_pending_resume(self):
        self.command("pause")
        old = self.c.request("agent", "resume", owner=True)
        stop = self.c.request("project", "stop")
        with self.assertRaises(ValueError):
            self.c.collect(old["number"])
        self.assertEqual(self.c.collect(stop["number"])["effective"], "stopped")
        self.assertEqual(self.command("step")["result"], "held")

    def test_stop_after_inflight_step(self):
        self.c.request("agent", "step")
        view = self.command("stop", "project")
        self.assertEqual(view["last_confirmed"]["progress"], 1)
        self.assertFalse(self.c._queue.running)
        self.assertFalse(view["dispatch_open"])

    def test_mismatched_response(self):
        bad = Receipt(Request(1, "agent", "pause"), Status(), "confirmed")
        with patch.object(self.c._worker, "handle", return_value=bad):
            self.assertEqual(self.command("stop")["result"], "unconfirmed")
        self.assertEqual(self.command("step")["result"], "unresolved")
        self.assertEqual(self.command("stop")["effective"], "stopped")

    def test_false_stop_receipt(self):
        with patch.object(self.c._worker, "handle", lambda r: Receipt(r, Status(), "confirmed")):
            report = self.command("stop")
            self.assertEqual(report["effective"], "unknown")
            self.assertFalse(report["dispatch_open"])

    def test_worker_failure(self):
        with patch.object(self.c._worker.adapter, "cancel", side_effect=RuntimeError("unavailable")):
            report = self.command("stop")
        self.assertEqual(report["effective"], "unknown")
        self.assertFalse(report["dispatch_open"])
        self.assertEqual(self.command("restart", owner=True)["result"], "unresolved")
        self.assertEqual(self.command("stop")["result"], "confirmed")

    def test_demo(self):
        data = run(DEMO.read_bytes())
        self.assertEqual(data, run(DEMO.read_bytes()))
        self.assertFalse(data["live_authority"])
        self.assertEqual(data["history"][-1]["last_confirmed"]["progress"], 3)
        self.assertEqual(data["history"][-1]["effective"], "stopped")
        self.assertNotIn("agent_counter", json.dumps(data))

    def test_invalid_inputs(self):
        for raw in ('[]', '[{"action":"step","action":"stop"}]',
                    '[{"action":"resume","target":"agent","owner":1}]',
                    '[{"action":"kill","target":"project","owner":true}]',
                    '[{"action":"stop","target":"other","owner":true}]'):
            with self.assertRaises(ValueError):
                run(raw)

    def test_cli_redacts_errors(self):
        result = subprocess.run([sys.executable, "-m", "acc.control"], input=b'{"private":1}',
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"private", result.stderr)

    def test_false_pause_receipt(self):
        with patch.object(self.c._worker, "handle", lambda r: Receipt(r, Status(), "confirmed")):
            self.assertEqual(self.command("pause")["effective"], "unknown")
        self.assertFalse(self.command("step")["dispatch_open"])

    def test_report(self):
        from acc.control_report import render
        page = render(DEMO.read_bytes())
        self.assertIn("default-src 'none'", page)
        self.assertIn("Arresto di emergenza", page)
        self.assertNotIn("agent_counter", page)
        self.assertNotIn("__HISTORY__", page)
        self.assertNotIn("fetch(", page)
