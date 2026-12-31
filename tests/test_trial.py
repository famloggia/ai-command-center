import unittest
from unittest.mock import Mock, patch

from acc.trial import EDITS, ROOT, SOURCE, candidate, trial


class TrialTests(unittest.TestCase):
    def test_isolated_copy(self):
        original = (ROOT / SOURCE).read_bytes()
        ask = Mock(return_value=EDITS)
        self.assertEqual(trial(ask, Mock()), (32896, 511))
        ask.assert_called_once()
        self.assertEqual(original, (ROOT / SOURCE).read_bytes())

    def test_reject_unapproved_edit(self):
        source = (ROOT / SOURCE).read_text()
        for changes in (dict(remember="checked.clear()"), dict(command="extra"),
                        dict(initialize="checked=set(); print('extra')")):
            self.assertRaises(RuntimeError, candidate, source, dict(EDITS, **changes))

    def test_source_drift(self):
        self.assertRaises(RuntimeError, candidate, "unrelated", EDITS)

    @patch("acc.trial.benchmark", return_value=(511, 8))
    def test_no_turn_for_resolved_problem(self, benchmark):
        ask = Mock()
        self.assertRaises(RuntimeError, trial, ask, Mock())
        ask.assert_not_called()
