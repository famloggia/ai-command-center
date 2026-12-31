import unittest
from unittest.mock import Mock, patch

from acc.adapter import Event
from acc.bridge import DEMO
from scripts.check_review import drill
from scripts.review_marker import review


class ReviewDrillTests(unittest.TestCase):
    def setUp(self):
        self.worker = Mock(return_value=(Event(DEMO, "finish", False), 0))
        self.binding = Mock()

    def test_both_interruption_points(self):
        for phase in ("dispatching", "result"):
            with patch("builtins.print") as output:
                drill(phase, self.binding, lambda: "retire-reviewed 1 " + phase, self.worker)
                output.assert_any_call("REVIEW", 1, phase)
                output.assert_any_call("PASS old ticket denied, fresh ticket eligible, no retry")
            self.worker.assert_called_once_with(DEMO)
            self.worker.reset_mock()

    def test_wrong_decision_never_retires(self):
        with patch("scripts.check_review.review", wraps=review) as operator, patch("builtins.print"):
            self.assertRaises(RuntimeError, drill, "result", self.binding,
                              lambda: "retire-reviewed 1 dispatching", self.worker)
            self.assertEqual(operator.call_count, 1)
            self.assertEqual(operator.call_args.args[1], ["status"])

    def test_unverified_worker_never_prompts(self):
        decide = Mock()
        self.worker.return_value = (Event(DEMO, "finish", True), 0)
        self.assertRaises(RuntimeError, drill, "dispatching", self.binding, decide, self.worker)
        decide.assert_not_called()

    def test_review_requires_exact_displayed_form(self):
        history = Mock()
        for seq in ("0", "-1", "01", "+1", "1_0", " 1", "１", str(2**63)):
            self.assertRaises(ValueError, review, history,
                              ["retire-reviewed", seq, "result"], self.binding)
        self.assertRaises(ValueError, review, history,
                          ["retire-reviewed", "1", "confirmed"], self.binding)
        self.binding.assert_not_called()
        history.retire.assert_not_called()
