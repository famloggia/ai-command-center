"""Offline integrated pilot. No GitHub reads, provider calls or real history."""
import json
import unittest
from unittest.mock import patch

from acc.adapter import Event
from scripts import check_integrated as drill


def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0


class IntegratedTests(unittest.TestCase):
    def setUp(self):
        for attr, target in (("sync", "scripts.check_integrated.check_backlog"),
                             ("execute", "acc.relay.execute")):
            stub = patch(target)
            setattr(self, attr, stub.start())
            self.addCleanup(stub.stop)
        self.execute.side_effect = marker
        self.decisions = []

    def decide(self, expected):
        self.decisions.append(expected)
        return expected

    def run_drill(self):
        return drill.run(lambda: None, self.decide)

    def test_scoped_recovery_and_redacted_record(self):
        result = self.run_drill()
        self.sync.assert_called_once_with()
        self.assertEqual(self.decisions, ["retire-reviewed project_aurora 1 result",
                                          "start-new project_aurora task_new corr_new"])
        self.assertEqual([c.args[0] for c in self.execute.call_args_list],
                         [drill.A, drill.B, drill.NEW])
        self.assertEqual([p["plan"]["waves"] for p in result["projects"]], [2, 1])
        self.assertEqual([p["plan"]["developers"] for p in result["projects"]], [1, 1])
        self.assertEqual([r["fixture_receipt"] for r in result["sequence"]], [False, True, True])
        self.assertEqual([r["events"] for r in result["sequence"]], [6, 6, 6])
        self.assertIsNone(result["measured_tokens"])
        self.assertFalse(result["accepted"])
        for raw in ("project_", "task_", "corr_", "run_", "thread", *drill.FIELDS):
            self.assertNotIn(raw, json.dumps(result))

    def test_sync_failure_prevents_all_orders(self):
        self.sync.side_effect = ConnectionError
        self.assertRaises(ConnectionError, self.run_drill)
        self.execute.assert_not_called()

    def test_wrong_retirement_blocks_fresh_work(self):
        self.assertRaises(RuntimeError, drill.run, lambda: None,
                          lambda text: text.replace("aurora", "beacon"))
        self.assertEqual(self.execute.call_count, 2)

    def test_retirement_does_not_authorize_another_order(self):
        self.assertRaises(RuntimeError, drill.run, lambda: None,
                          lambda text: text if text.startswith("retire") else "")
        self.assertEqual(self.execute.call_count, 2)

    def test_missing_event_stops_before_beacon(self):
        self.execute.side_effect = lambda grant, emit: (Event(grant, "finish", False), 0)
        self.assertRaises(RuntimeError, self.run_drill)
        self.execute.assert_called_once()

    def test_unrelated_disconnect_is_not_the_planned_fault(self):
        self.execute.side_effect = ConnectionError
        self.assertRaises(RuntimeError, self.run_drill)
        self.execute.assert_called_once()

    def test_wrong_receipt_after_reopen_blocks_review(self):
        with patch.object(drill, "task_usage", side_effect=[None, dict.fromkeys(drill.FIELDS)]):
            self.assertRaises(RuntimeError, self.run_drill)
        self.assertEqual(self.decisions, [])
        self.assertEqual(self.execute.call_count, 2)

    def test_unexpected_receipt_on_interrupted_task(self):
        with patch.object(drill, "task_usage", return_value={}):
            self.assertRaises(RuntimeError, self.run_drill)
        self.execute.assert_called_once()

    def test_lost_prior_log_detected_after_fresh_task(self):
        resume = drill.resume

        def truncate(history, session, cursor=0):
            rows = resume(history, session, cursor)
            return rows[1:] if len(rows) == 12 else rows

        with patch.object(drill, "resume", side_effect=truncate):
            self.assertRaises(RuntimeError, self.run_drill)
        self.assertEqual(self.execute.call_count, 3)
