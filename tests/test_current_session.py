import tempfile
import unittest
from pathlib import Path

from acc.current_session import exclusive, validate


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path.cwd().resolve()
        self.thread = dict(id="fixture", modelProvider="openai", turns=[], cwd=str(self.root))
        self.usage = dict(ordinaryUsageAllowed=True, rateLimits=dict(
            planType="plus", credits=dict(hasCredits=False, unlimited=False)))

    def verify(self, auth="chatgpt"):
        validate(dict(account=dict(type=auth)), self.usage, self.thread, "fixture", self.root)

    def test_exact_binding(self):
        self.verify()
        self.assertRaises(RuntimeError, self.verify, "apiKey")
        for field, value in [("id", "other"), ("cwd", str(self.root.parent)),
                             ("turns", [1]), ("modelProvider", "other")]:
            old = self.thread[field]
            self.thread[field] = value
            self.assertRaises(RuntimeError, self.verify)
            self.thread[field] = old

    def test_unknown_or_paid(self):
        for value in (None, False, 1):
            self.usage["ordinaryUsageAllowed"] = value
            self.assertRaises(RuntimeError, self.verify)
        self.usage["ordinaryUsageAllowed"] = True
        self.usage["rateLimits"]["credits"]["hasCredits"] = True
        self.assertRaises(RuntimeError, self.verify)

    def test_same_root_busy_until_release(self):
        with tempfile.TemporaryDirectory() as directory:
            with exclusive(directory):
                with self.assertRaises(BlockingIOError), exclusive(directory):
                    self.fail("duplicate binding")
            with exclusive(directory):
                pass
