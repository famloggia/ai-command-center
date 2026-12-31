import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class StartupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "acc.portfolio", *args],
                              env=dict(os.environ, HOME=str(self.root)), timeout=6,
                              text=True, capture_output=True)

    def test_check_modes(self):
        self.assertIn("OK · demo", self.cli("--demo", "--check").stdout)
        self.assertFalse((self.root / ".ai-command-center").exists())
        self.assertIn("OK · local catalog", self.cli("--check").stdout)
        self.assertEqual(self.cli("--check").returncode, 0)

    def test_invalid_configuration_precedes_storage(self):
        for args in [("--port", "-1"), ("--port", "65536"), ("--port", "sensitive"),
                     ("--host", "sensitive"), ("--demo", "--store", "sensitive"),
                     ("--observe", "sensitive", "--check")]:
            result = self.cli(*args)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("sensitive", result.stderr)
        self.assertFalse((self.root / ".ai-command-center").exists())

    def test_private_error(self):
        path = self.root / "sensitive"
        path.mkdir()
        path.chmod(0o755)
        result = self.cli("--store", str(path), "--check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("permissions", result.stderr)
        self.assertNotIn(str(path), result.stderr)
