import unittest
from unittest.mock import patch

from acc.adapter import Event
from scripts import check_pilot as suite


def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0


class PilotTests(unittest.TestCase):
    def setUp(self):
        execute = patch("acc.relay.execute", side_effect=marker)
        self.execute = execute.start()
        self.addCleanup(execute.stop)
        metrics = patch.object(suite, "sample", return_value=dict(
            active_processes=1, cpu_percent=0, rss_bytes=100, private="excluded"))
        self.sample = metrics.start()
        self.addCleanup(metrics.stop)

    def test_scoped_run(self):
        result = suite.run(lambda: None)
        self.assertEqual([call.args[0] for call in self.execute.call_args_list], [suite.B, suite.A])
        self.assertEqual(result["plans"], [dict(developers=1, waves=i) for i in (3, 4)])
        self.assertEqual(result["verified_events"], [6, 6])
        self.assertEqual(result["runner"], dict(cpu_percent=0, rss_bytes=100))
        self.assertIsNone(result["measured_tokens"])
        self.assertFalse(result["independent_agent_handoff"])
        self.assertFalse(result["accepted"])
        self.assertEqual(result["simulated_recovery"],
                         ["hold", "hold", "retry", "duplicate", "stale", "manual", "manual"])

    def test_binding_denial_stops_both(self):
        def deny():
            raise PermissionError
        with self.assertRaises(PermissionError):
            suite.run(deny)
        self.execute.assert_not_called()

    def test_duplicate_project(self):
        with patch.object(suite, "B", suite.A), self.assertRaises(RuntimeError):
            suite.run(lambda: None)
        self.execute.assert_not_called()

    def test_partial_log(self):
        with patch.object(suite, "pilot", return_value=[6, 5]), self.assertRaises(RuntimeError):
            suite.run(lambda: None)
        self.sample.assert_not_called()

    def test_missing_metric_stops_without_retry(self):
        self.sample.return_value["cpu_percent"] = None
        with self.assertRaises(RuntimeError):
            suite.run(lambda: None)
        self.assertEqual(self.execute.call_count, 2)
