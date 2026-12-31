"""Defensive checks with an isolated catalog, synthetic markers and no provider."""
import base64
import getpass
import io
import os
import tempfile
import threading
import unittest
import warnings
from contextlib import closing, redirect_stderr
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import Mock, patch

from acc.bridge import Bridge, DEMO, arguments
from acc.collector import minimize
from acc.portfolio import local_server, main, private_access
from acc.registry import Registry
from scripts.check_privacy import inspect_text


class LocalAccess(unittest.TestCase):
    def setUp(self):
        store = tempfile.TemporaryDirectory()
        self.addCleanup(store.cleanup)
        self.root = Path(store.name).resolve()
        self.catalog = Registry(self.root / "private")
        self.catalog.change("create", "project_sample", dict(
            name="Synthetic <label>", owners=["owner-canary"], repository="studio/sample",
            settings={"description": "note-canary"}, workspace=str(self.root)))
        phrase = "synthetic-only-" + "x" * 10
        with patch("acc.portfolio.sys.stdin.isatty", return_value=True), \
                patch("acc.portfolio.getpass.getpass", return_value=phrase):
            self.server = local_server(self.catalog, None, 0)
        self.auth = "Basic " + base64.b64encode(("acc:" + phrase).encode()).decode()
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def request(self, route, expected, *, authenticated=True, extra=(), method="GET"):
        with closing(HTTPConnection(*self.server.server_address, timeout=3)) as client:
            client.putrequest(method, route)
            if authenticated:
                client.putheader("Authorization", self.auth)
            for key, value in extra:
                client.putheader(key, value)
            client.endheaders()
            response = client.getresponse()
            body = response.read()
        self.assertEqual(response.status, expected)
        self.assertEqual(response.getheader("Cache-Control"), "no-store")
        self.assertEqual(response.getheader("Referrer-Policy"), "no-referrer")
        self.assertEqual(response.getheader("Cross-Origin-Resource-Policy"), "same-origin")
        self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
        if expected != 200:
            self.assertEqual(body, b"")
        if expected == 401:
            self.assertEqual(response.getheader("WWW-Authenticate"), 'Basic realm="ACC local"')
        return body

    def test_gate_precedes_read(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        with patch("acc.portfolio.portfolio") as read, patch("acc.portfolio.snapshot") as events, \
                patch("acc.portfolio.dashboard") as usage:
            for route in ("/", "/health", "/console", "/team", "/approvals", "/events", "/usage", "/usage-data"):
                self.request(route, 401, authenticated=False,
                             extra=[("X-ACC-Console", "1"), ("X-ACC-Usage", "1")])
            read.assert_not_called()
            events.assert_not_called()
            usage.assert_not_called()

    def test_ambiguous_headers(self):
        self.request("/", 401, extra=[("Authorization", self.auth)])
        self.request("/", 401, authenticated=False, extra=[("Authorization", "invalid")])
        self.request("/", 403, extra=[("Host", "other.invalid")])
        self.request("/events", 403, extra=[("X-ACC-Console", "1")] * 2)

    def test_origin(self):
        origin = "http://127.0.0.1:" + str(self.server.server_port)
        self.request("/health", 200, extra=[("Origin", origin), ("Sec-Fetch-Site", "same-origin")])
        self.request("/", 403, extra=[("Origin", "https://other.invalid")])
        self.request("/", 403, extra=[("Sec-Fetch-Site", "cross-site")])
        self.request("/", 403, extra=[("Origin", origin)] * 2)

    def test_browser_launcher_only_reaches_synthetic_landing(self):
        navigation = [("Sec-Fetch-Site", "cross-site"), ("Sec-Fetch-Mode", "navigate"),
                      ("Sec-Fetch-Dest", "document")]
        self.request("/", 403, extra=navigation)
        with local_server(None, [], 0) as demo:
            thread = threading.Thread(target=demo.serve_forever, args=(0.01,), daemon=True)
            thread.start()
            try:
                with patch.object(self, "server", demo):
                    self.request("/", 200, authenticated=False, extra=navigation)
                    self.request("/events", 403, authenticated=False, extra=navigation)
                    self.request("/", 403, authenticated=False, extra=navigation[:1])
            finally:
                demo.shutdown()
                thread.join(2)

    def test_catalog_fields_and_escaping(self):
        body = self.request("/", 200)
        self.assertIn(b"Synthetic \\u003clabel>", body)
        for hidden in (b"<label>", b"owner-canary", b"note-canary", str(self.root).encode(),
                       self.auth.encode(), b"synthetic-only-"):
            self.assertNotIn(hidden, body)

    def test_errors_are_empty_and_quiet(self):
        output = io.StringIO()
        with redirect_stderr(output):
            self.request("/unknown-canary", 404)
            self.request("/", 501, method="POST")
            with patch("acc.portfolio.portfolio", side_effect=ValueError("private-canary")):
                self.request("/health", 503)
        self.assertEqual(output.getvalue(), "")

    def test_private_json_requires_view_header(self):
        with patch("acc.portfolio.snapshot", return_value={"demo": False}) as events, \
                patch("acc.portfolio.dashboard", return_value={"demo": False}) as usage:
            self.request("/events", 403)
            self.request("/usage-data", 403)
            self.request("/usage-data?period=7&period=14", 400, extra=[("X-ACC-Usage", "1")])
            events.assert_not_called()
            usage.assert_not_called()
            self.request("/events", 200, extra=[("X-ACC-Console", "1")])
            self.request("/usage-data", 200, extra=[("X-ACC-Usage", "1")])
            events.assert_called_once_with(False)
            usage.assert_called_once_with(False, resources=False)

    def test_access_change_stops_reads(self):
        self.catalog.path.parent.chmod(0o755)
        self.request("/", 503)

    def test_changed_file_stops_reads(self):
        self.catalog.path.chmod(0o644)
        self.request("/health", 503)

    def test_replaced_path_stops_reads(self):
        original = self.catalog.path.rename(self.root / "preserved.sqlite")
        self.catalog.path.symlink_to(original)
        self.request("/", 503)
        self.assertTrue(original.is_file())

    def test_shared_file_stops_reads(self):
        os.link(self.catalog.path, self.root / "alias")
        self.request("/", 503)

    def test_mixed_mode_rejected(self):
        with self.assertRaises(ValueError):
            local_server(self.catalog, [], 0)


class Boundaries(unittest.TestCase):
    def test_no_terminal(self):
        with patch("acc.portfolio.sys.stdin.isatty", return_value=False), \
                patch("acc.portfolio.getpass.getpass") as prompt, self.assertRaises(ValueError):
            private_access()
        prompt.assert_not_called()

    def test_headless_startup_precedes_storage(self):
        with patch("acc.portfolio.sys.stdin.isatty", return_value=False), \
                patch("sys.argv", ["portfolio"]), patch("acc.portfolio.Registry") as catalog, \
                self.assertRaises(SystemExit):
            main()
        catalog.assert_not_called()

    def test_echo_fallback_refused(self):
        def warn(_):
            warnings.warn("synthetic", getpass.GetPassWarning)
        with patch("acc.portfolio.sys.stdin.isatty", return_value=True), \
                patch("acc.portfolio.getpass.getpass", side_effect=warn), self.assertRaises(getpass.GetPassWarning):
            private_access()

    def test_invalid_input(self):
        for phrase in ("", "short", "x"*129, "x"*16+" "):
            with patch("acc.portfolio.sys.stdin.isatty", return_value=True), \
                    patch("acc.portfolio.getpass.getpass", return_value=phrase), self.assertRaises(ValueError):
                private_access()

    def test_command_and_path_not_accepted(self):
        dispatch = Mock()
        bridge = Bridge(DEMO, dispatch)
        call = dict(name="acc_probe", arguments=arguments(DEMO))
        for key in ("cwd", "command", "path", "message"):
            for params in (dict(call, **{key: "synthetic"}), dict(call, arguments=dict(arguments(DEMO), **{key: "synthetic"}))):
                reply = bridge.handoff(params)
                self.assertTrue(reply["isError"])
                self.assertNotIn("synthetic", str(reply))
        dispatch.assert_not_called()

    def test_redaction_and_publication_check(self):
        marker = "gh" + "p_" + "Z"*24
        for kind in ("stdout", "stderr", "error"):
            self.assertEqual(minimize(kind, marker), "[redacted]")
        self.assertIn("credential", inspect_text(marker))
