import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import mac_demo


class MacDemoTests(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        capture = redirect_stdout(self.output)
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)

    def test_check_and_rejected_options_never_serve(self):
        with patch("acc.portfolio.Registry") as registry, patch("acc.portfolio.local_server") as server:
            self.assertEqual(mac_demo.main(["--check"]), 0)
            for flag in ("--private-store", "--live", "--port", "--observe"):
                self.assertEqual(mac_demo.main([flag]), 2)
            registry.assert_not_called()
            server.assert_not_called()

    def test_only_demo_and_interrupt_closes_listener(self):
        with patch("acc.portfolio.local_server") as create, patch.object(mac_demo, "show") as show:
            server = create.return_value.__enter__.return_value
            server.server_port = 54321
            server.serve_forever.side_effect = KeyboardInterrupt
            self.assertEqual(mac_demo.main([]), 0)
            registry, sample, port = create.call_args.args
            self.assertIsNone(registry)
            self.assertTrue(sample)
            self.assertEqual(port, 0)
            show.assert_called_once_with("http://127.0.0.1:54321/")
            create.return_value.__exit__.assert_called_once()

    def test_browser_failure_keeps_manual_fallback(self):
        with patch("subprocess.run", side_effect=OSError) as launch:
            mac_demo.show("http://127.0.0.1:54321/")
            self.assertEqual(launch.call_args.args[0], ["/usr/bin/open", "http://127.0.0.1:54321/"])
            self.assertIn("Copia", self.output.getvalue())

    def test_unavailable_port(self):
        with patch("acc.portfolio.local_server", side_effect=OSError), patch.object(mac_demo, "show") as show:
            self.assertEqual(mac_demo.main([]), 1)
            show.assert_not_called()

    def test_isolated_entry_from_another_directory(self):
        root = Path(__file__).resolve().parents[1]
        entry = root / "Avvia AI Command Center.command"
        command = [entry] if sys.platform == "darwin" else [
            sys.executable, "-I", "-S", "-B", root / "scripts/mac_demo.py"]
        result = subprocess.run([*command, "--check"], cwd=root.parent,
                                capture_output=True, timeout=15, check=True)
        self.assertIn(b"Demo pronta", result.stdout)
