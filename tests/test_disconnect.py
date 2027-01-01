import subprocess
import sys
import unittest
from dataclasses import replace
from unittest.mock import patch

from acc.adapter import Event
from acc.journal import Journal
from scripts import check_disconnect as drill


def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0


class DisconnectTests(unittest.TestCase):
    def setUp(self):
        for name, target in (("sync", "scripts.check_disconnect.Sync"),
                             ("execute", "acc.relay.execute")):
            mock = patch(target)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)
        self.execute.side_effect = marker
        self.issues = self.sync.return_value.read.return_value.issues = {
            i: dict(number=i, state="open" if i == 47 else "closed") for i in [46, 47, 77]}

    def test_disconnect_isolation(self):
        result = drill.run(lambda: None)
        self.assertEqual([c.args[0] for c in self.execute.call_args_list], [drill.A, drill.B])
        self.assertEqual(result["first"], "unconfirmed-review-required")
        self.assertEqual(result["second"], "confirmed")
        self.assertIsNone(result["measured_tokens"])
        self.assertFalse(result["accepted"])
        self.sync.return_value.read.assert_called_once_with()

    def test_backlog_change_prevents_dispatch(self):
        self.issues[47]["state"] = "closed"
        with self.assertRaises(RuntimeError):
            drill.run(lambda: None)
        self.execute.assert_not_called()

    def test_no_dispatch_if_offline(self):
        self.sync.return_value.read.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            drill.run(lambda: None)
        self.execute.assert_not_called()

    def test_denied_recheck(self):
        def deny():
            raise PermissionError
        with self.assertRaises(PermissionError):
            drill.run(deny)
        self.execute.assert_not_called()

    def test_worker_disconnect_is_not_missing_ack(self):
        self.execute.side_effect = ConnectionError
        with self.assertRaises((ConnectionError, RuntimeError)):
            drill.run(lambda: None)
        self.assertEqual(self.execute.call_count, 1)

    def test_missing_event_fails(self):
        self.execute.side_effect = lambda grant, emit: (Event(grant, "finish", False), 0)
        with self.assertRaises(RuntimeError):
            drill.run(lambda: None)

    def test_explicit_decisions_preserve_both_streams(self):
        decisions = []

        def decide(expected):
            decisions.append(expected)
            return expected

        result = drill.run(lambda: None, decide)
        self.assertEqual(decisions, ["retire-reviewed project_aurora 1 result",
                                     "start-new project_aurora task_new corr_new"])
        self.assertEqual([c.args[0] for c in self.execute.call_args_list],
                         [drill.A, drill.B, replace(drill.A, task_id="task_new",
                                                         correlation_id="corr_new")])
        self.assertEqual(result["review"]["original"], "retired-unconfirmed")
        self.assertTrue(result["review"]["other_project_unchanged"])
        self.assertFalse(result["accepted"])

    def test_declined_wrong_project_or_stale_review(self):
        for decision in ("", "retire-reviewed project_beacon 1 result",
                         "retire-reviewed project_aurora 2 result",
                         "retire-reviewed project_aurora 1 dispatching"):
            self.execute.reset_mock()
            with patch.object(Journal, "retire") as retire, self.assertRaises(RuntimeError):
                drill.run(lambda: None, lambda _: decision)
            retire.assert_not_called()
            self.assertEqual(self.execute.call_count, 2)

    def test_retirement_does_not_authorize_new_work(self):
        answers = iter(["retire-reviewed project_aurora 1 result",
                        "start-new project_aurora task_demo corr_new"])
        with self.assertRaises(RuntimeError):
            drill.run(lambda: None, lambda _: next(answers))
        self.assertEqual(self.execute.call_count, 2)

    def test_revoked_after_decision(self):
        for stop in ("retire-reviewed", "start-new"):
            revoked = False

            def check():
                if revoked:
                    raise PermissionError

            def decide(expected):
                nonlocal revoked
                revoked = expected.startswith(stop)
                return expected

            self.execute.reset_mock()
            with self.assertRaises(PermissionError):
                drill.run(check, decide)
            self.assertEqual(self.execute.call_count, 2)

    def test_new_task_failure_never_retries(self):
        def execute(grant, emit):
            if grant.task_id == "task_new":
                raise ConnectionError
            return marker(grant, emit)

        self.execute.side_effect = execute
        with self.assertRaises((ConnectionError, RuntimeError)):
            drill.run(lambda: None, lambda expected: expected)
        self.assertEqual(self.execute.call_count, 3)

    def test_bad_evidence_never_prompts(self):
        self.execute.side_effect = lambda grant, emit: (Event(grant, "finish", False), 0)
        with patch("scripts.check_disconnect.prompt") as decide, self.assertRaises(RuntimeError):
            drill.run(lambda: None, decide)
        decide.assert_not_called()

    def test_piped_decisions_rejected_before_drill(self):
        result = subprocess.run([sys.executable, "-m", "scripts.check_disconnect", "--resume"],
                                input="retire-reviewed project_aurora 1 result\n",
                                text=True, capture_output=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("interactive terminal", result.stderr)
        self.assertEqual(result.stdout, "")
