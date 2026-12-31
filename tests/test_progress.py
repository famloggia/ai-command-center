import unittest

from acc.progress import progress


def issue(key, **overrides):
    return dict({"id": key, "eligible": True, "release": "R1", "state": "DONE",
                 "verified": True, "revision": "a" * 40}, **overrides)


class ProgressTests(unittest.TestCase):
    def test_only_accepted_with_revision(self):
        result = progress([issue(1), issue(2, verified=False), issue(3, revision=None),
                           issue(4, state=None), issue(5, state="VERIFY")])
        self.assertEqual((result["done"], result["total"], result["percent"]), (1, 5, 20))
        self.assertEqual((result["unknown"], result["unverified"]), (1, 2))

    def test_hierarchy_and_release_boundaries(self):
        rows = [issue(1), issue(2, parent=1), issue(3, parent=2), issue(4, eligible=False),
                issue(5, parent=1, release="R2", state="TODO")]
        self.assertEqual(progress(rows)["percent"], 50)
        self.assertEqual(progress(rows, "R1")["total"], 1)
        self.assertEqual(progress(rows, "R2")["percent"], 0)

    def test_incomplete_scope_never_displays_100(self):
        rows = [issue(i) for i in range(1, 2501)] + [issue(2501, state="DOING")]
        self.assertLess(progress(rows)["percent"], 100)

    def test_missing_and_empty(self):
        self.assertIsNone(progress(None)["total"])
        for items in ([], [issue(1, eligible=False)]):
            self.assertEqual(progress(items)["total"], 0)
            self.assertIsNone(progress(items)["percent"])
        self.assertIsNone(progress([])["delta"])

    def test_scope_change_and_churn(self):
        previous = [issue(1), issue(2)]
        result = progress([issue(2), issue(3), issue(4)], previous=previous)
        self.assertEqual((result["previous_total"], result["delta"], result["added"],
                          result["removed"]), (2, 1, 2, 1))
        self.assertEqual(progress([], previous=previous)["delta"], -2)

    def test_reject_ambiguous_inputs(self):
        for rows in ([issue(1), issue(1)], [issue(1, parent=1)], [issue(1, parent=2)],
                     [issue(1, parent=2), issue(2, parent=1)], [issue(1, eligible=1)],
                     [issue(1, verified="true")], [issue(1, revision="short")]):
            with self.assertRaises(ValueError):
                progress(rows)

    def test_padding_cannot_hide_unfinished_work(self):
        for value in ("R1 ", " R1", "R1\t", "\u00a0R1", "R1\n", ""):
            rows = [issue(1), issue(2, release=value, state="TODO")]
            self.assertRaises(ValueError, progress, rows, "R1")
            self.assertRaises(ValueError, progress, rows)
            self.assertRaises(ValueError, progress, [], "R1", rows)
            self.assertRaises(ValueError, progress, None, value)
        rows = [issue(1), issue(2, state="TODO")]
        self.assertEqual(progress(rows, "R1")["percent"], 50)
        self.assertEqual(progress([issue(1, release="Sprint 1")], "Sprint 1")["percent"], 100)
