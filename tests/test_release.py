import unittest
from unittest.mock import patch

from scripts.check_release import ACCEPTED, main, matches_decision


class ReleaseChecks(unittest.TestCase):
    def test_exact_approved_findings(self):
        self.assertEqual(len(ACCEPTED), 4)
        self.assertTrue(matches_decision({"metadata-email": 4}, ACCEPTED))

    def test_replacement_at_equal_count(self):
        changed = set(ACCEPTED)
        changed.pop()
        changed.add(("0" * 40, "email"))
        self.assertFalse(matches_decision({"metadata-email": 4}, changed))

    def test_other_category_or_incomplete_scan(self):
        for findings in ({}, {"metadata-email": 3}, {"metadata-email": 5},
                         {"metadata-email": 4, "credential": 1}):
            self.assertFalse(matches_decision(findings, ACCEPTED))
        self.assertFalse(matches_decision({"metadata-email": 4}, set()))

    @patch("scripts.check_release.git", side_effect=[b"revision", b"modified"])
    def test_dirty_checkout_stops_before_tests(self, _git):
        with self.assertRaisesRegex(SystemExit, "STOP clean checkout"):
            main()
