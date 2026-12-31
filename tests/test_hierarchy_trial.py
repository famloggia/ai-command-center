"""Reproducible performance gate for a disposable copy of acc.progress."""
import unittest

from acc.progress import progress


class Counted(dict):
    visits = 0

    def get(self, key, default=None):
        if key == "parent":
            Counted.visits += 1
        return super().get(key, default)


def measure(calculate):
    rows = [Counted(id=i, parent=i-1 if i > 1 else None, release="R1",
                    eligible=True, state="TODO") for i in range(1, 257)]
    Counted.visits = 0
    result = calculate(rows)
    if result["total"] != 1 or result["done"] != 0:
        raise ValueError("incorrect leaf count")
    return Counted.visits


class HierarchyTests(unittest.TestCase):
    def test_deep_cycle_and_missing_reference(self):
        rows = [dict(id=i, parent=i-1 if i > 1 else None, release="R1", eligible=True)
                for i in range(1, 257)]
        for parent in (255, 257):
            rows[0]["parent"] = parent
            self.assertRaises(ValueError, progress, rows)

    def test_shared_ancestors(self):
        rows = [dict(id=i, parent=i // 2 or None, release="R1", eligible=True)
                for i in range(1, 64)]
        self.assertEqual(progress(rows)["total"], 32)
