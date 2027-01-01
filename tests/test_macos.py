"""Simulate the native boundary without displaying a dialog."""
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from scripts import check_macos as diagnostic


class MacTests(unittest.TestCase):
    def setUp(self):
        stub = patch.object(subprocess, "run")
        self.run = stub.start()
        self.addCleanup(stub.stop)

    def invoke(self, *args, tty=True):
        out = io.StringIO()
        with patch.object(sys, "argv", ["check", *args]), redirect_stdout(out), \
                patch.object(sys, "stdin", Mock(isatty=Mock(return_value=tty))):
            diagnostic.main()
        return out.getvalue()

    def test_no_default_or_live_mode(self):
        for args in ([], ["--live"], ["--authenticate", "other"]):
            self.assertRaises(SystemExit, self.invoke, *args)
        self.assertRaises(SystemExit, self.invoke, "--authenticate", tty=False)
        self.run.assert_not_called()

    def test_availability_is_distinct(self):
        self.run.return_value.stdout = b"--availability"
        self.assertIn("policy-available", self.invoke("--availability", tty=False))
        self.assertEqual(self.run.call_args.args[0][-1], "--availability")

    def test_fixed_diagnostic_scope(self):
        self.run.return_value.stdout = diagnostic.DIAGNOSTIC.encode()
        self.assertIn("diagnostic-authenticated", self.invoke("--authenticate"))
        self.assertEqual(self.run.call_args.args[0][-1], diagnostic.DIAGNOSTIC)
        self.assertEqual(self.run.call_args.kwargs["timeout"], 180)
        self.assertEqual(self.run.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertTrue(self.run.call_args.kwargs["check"])

    def test_mismatch_and_unexpected_output_stop(self):
        for reply in (b"", b"--availability", b"private-data"):
            self.run.return_value.stdout = reply
            with self.assertRaises(SystemExit) as stopped:
                self.invoke("--authenticate")
            self.assertEqual(str(stopped.exception), "STOP macOS diagnostic invalid-response")

    def test_native_error_categories_never_expose_input(self):
        for code, label in [(20, "unavailable"), (21, "user-cancelled"),
                            (22, "system-cancelled"), (23, "authentication-failed"),
                            (24, "interaction-unavailable"), (25, "locked-out"),
                            (26, "native-error"), (1, "helper-error")]:
            self.run.side_effect = subprocess.CalledProcessError(code, "private-data")
            with self.assertRaises(SystemExit) as stopped:
                self.invoke("--authenticate")
            self.assertEqual(str(stopped.exception), "STOP macOS diagnostic " + label)

    def test_timeout_once(self):
        self.run.side_effect = subprocess.TimeoutExpired("private-data", 180)
        with self.assertRaises(SystemExit) as stopped:
            self.invoke("--authenticate")
        self.assertEqual(str(stopped.exception), "STOP macOS diagnostic timeout")
        self.run.assert_called_once()
