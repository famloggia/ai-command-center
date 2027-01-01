import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from acc.bridge import DEMO
from acc.journal import journal
from acc.receipt_check import compare
from acc.usage import record


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.session = DEMO.session
        self.total = dict(inputTokens=107, outputTokens=13, cachedInputTokens=0)

    def test_exact_readback_and_duplicate(self):
        args = (self.session, "fixture", self.total)
        with journal(self.root) as db:
            self.assertTrue(record(db, *args))
            self.assertFalse(record(db, *args))
        with journal(self.root, readonly=True) as db:
            self.assertEqual(compare(db, *args),
                             "PASS one dated receipt matches final provider input and output, cached input")

    def test_missing_output(self):
        args = (self.session, "fixture", dict(inputTokens=12))
        with journal(self.root) as db:
            record(db, *args)
            self.assertTrue(compare(db, *args).startswith("UNAVAILABLE"))

    def test_reject_foreign_or_changed(self):
        with journal(self.root) as db:
            record(db, self.session, "fixture", self.total)
            for args in [(self.session, "other", self.total),
                         (replace(self.session, project_id="project_other"), "fixture", self.total),
                         (self.session, "fixture", dict(self.total, cachedInputTokens=None))]:
                with self.assertRaises(ValueError):
                    compare(db, *args)

    def test_exclude_old_receipt(self):
        args = (self.session, "fixture", self.total)
        with journal(self.root) as db:
            record(db, *args)
            db.db.execute("UPDATE token_dates_v1 SET day=date('now','-30 days')")
            with self.assertRaises(ValueError):
                compare(db, *args)
