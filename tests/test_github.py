import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict, replace
from email.message import Message
from pathlib import Path
from unittest.mock import call, patch

from acc.github import LIMIT, Mapping, main, registered, verify
from acc.registry import Registry

PUBLIC = Mapping("project_sample", "demo/sample", 111, 222, "public")
PRIVATE = replace(PUBLIC, visibility="private", account="reader", account_id=333)
USER = dict(type="User", login="reader", id=333)
REPO = dict(full_name="demo/sample", id=111, owner=dict(login="demo", id=222),
            visibility="public", private=False, disabled=False)
HIDDEN = dict(REPO, visibility="private", private=True, permissions=dict(pull=True, push=False))


class MappingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.registry = Registry(self.root)
        self.file = self.root / "mapping.json"
        self.file.write_text(json.dumps(asdict(PRIVATE)))
        self.file.chmod(0o600)
        self.registry.change("create", PUBLIC.project_id, dict(
            name="Sample", repository=PUBLIC.repository, workspace=str(self.root), owners=["team"]))

    def test_existing_mapping_no_catalog_changes(self):
        before = self.registry.path.read_bytes()
        self.assertEqual(registered(self.root, self.file), PRIVATE)
        self.assertEqual(before, self.registry.path.read_bytes())

    def test_catalog_edits_do_not_grant_access(self):
        self.registry.change("edit", PUBLIC.project_id, dict(repository="demo/changed"))
        with self.assertRaises(ValueError):
            registered(self.root, self.file)
        self.registry.change("edit", PUBLIC.project_id, dict(repository=PUBLIC.repository))
        self.registry.change("archive", PUBLIC.project_id, {})
        with self.assertRaises(ValueError):
            registered(self.root, self.file)

    def test_private_files_and_strict_schema(self):
        self.file.chmod(0o644)
        with self.assertRaises(ValueError):
            registered(self.root, self.file)
        self.file.chmod(0o600)
        for data in ('{"repository":"x","repository":"y"}', json.dumps(dict(asdict(PRIVATE), token="x"))):
            self.file.write_text(data)
            with self.assertRaises((ValueError, TypeError)):
                registered(self.root, self.file)
        link = self.root / "link"
        link.symlink_to(self.file)
        with self.assertRaises(ValueError):
            registered(self.root, link)

    def test_interactive_credential_stays_out_of_output_and_store(self):
        before = self.registry.path.read_bytes()
        with patch("sys.argv", ["github", "--store", str(self.root), "--approval", str(self.file)]), \
                patch("sys.stdin.isatty", return_value=True), \
                patch("acc.github.getpass.getpass", return_value="hidden_fixture"), \
                patch("acc.github.get", side_effect=[USER, HIDDEN]), patch("builtins.print") as output:
            main()
        self.assertNotIn("hidden_fixture", str(output.call_args))
        self.assertEqual(self.registry.path.read_bytes(), before)
        self.assertEqual(set(self.root.iterdir()), {self.file, self.registry.path})

    def test_no_prompt_or_network_without_terminal(self):
        with patch("sys.argv", ["github", "--store", str(self.root), "--approval", str(self.file)]), \
                patch("sys.stdin.isatty", return_value=False), patch("acc.github.getpass.getpass") as ask, \
                patch("acc.github.get") as request:
            with self.assertRaises(ValueError):
                main()
            ask.assert_not_called()
            request.assert_not_called()

    def test_invalid_target_or_missing_account(self):
        for name in ("demo/..", "demo/a?b", "demo/a/b", "demo/@", "https://invalid.invalid"):
            with self.assertRaises(ValueError):
                replace(PUBLIC, repository=name)
        for changes in (dict(visibility="private"), dict(owner_id=True), dict(account="demo"),
                        dict(repository_id=-1), dict(visibility="internal")):
            with self.assertRaises(ValueError):
                replace(PUBLIC, **changes)


class AccessTests(unittest.TestCase):
    @patch("acc.github.get", return_value=REPO)
    def test_public_anonymous_and_no_credential_fallback(self, get):
        result = verify(PUBLIC)
        self.assertEqual(result["identity"], "anonymous")
        with self.assertRaises(ValueError):
            verify(PUBLIC, "fixture")
        with self.assertRaises(ValueError):
            verify(PRIVATE)
        get.assert_called_once_with("/repos/demo/sample", None)

    @patch("acc.github.get", side_effect=[USER, HIDDEN])
    def test_private_identity_first_and_minimized_output(self, get):
        result = verify(PRIVATE, "fixture")
        self.assertEqual(get.call_args_list, [call("/user", "fixture"), call("/repos/demo/sample", "fixture")])
        self.assertEqual(result, dict(identity="verified", owner="verified", repository="verified",
                                      visibility="private", access="read-only"))

    @patch("acc.github.get")
    def test_wrong_account_stops_before_repository(self, get):
        for change in (dict(id=334), dict(login="other"), dict(type="Bot")):
            get.reset_mock()
            get.return_value = dict(USER, **change)
            with self.assertRaises(ValueError):
                verify(PRIVATE, "fixture")
            get.assert_called_once_with("/user", "fixture")

    @patch("acc.github.get")
    def test_transfer_replacement_visibility_and_access(self, get):
        for change in (dict(id=112), dict(owner=dict(login="demo", id=333)),
                       dict(owner=dict(login="other", id=222)), dict(full_name="demo/other"),
                       dict(private=False), dict(visibility="public"), dict(disabled=True),
                       dict(permissions=None), dict(permissions={"pull": 1}), dict(permissions={"pull": False})):
            get.side_effect = [USER, dict(HIDDEN, **change)]
            with self.assertRaises(ValueError):
                verify(PRIVATE, "fixture")

    @patch("acc.github.http.client.HTTPSConnection")
    def test_fixed_host_get_only_no_redirect_or_retry(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value.__enter__.return_value
        for status in (301, 302, 307, 401, 403, 404, 429, 500):
            connection.reset_mock()
            response.status = status
            with self.assertRaises(ValueError):
                verify(PRIVATE, "fixture")
            connection.assert_called_once_with("api.github.com", timeout=10)
            self.assertEqual(client.request.call_args.args, ("GET", "/user"))
            self.assertEqual(client.request.call_count, 1)
            response.read.assert_not_called()

    @patch("acc.github.http.client.HTTPSConnection")
    def test_transport_boundaries(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "application/json"
        for body in (b" " * (LIMIT+1), b'{"id":1,"id":2}', b'[]'):
            response.read.return_value = body
            with self.assertRaises(ValueError):
                verify(PUBLIC)
        response.read.return_value = json.dumps(REPO).encode()
        verify(PUBLIC)
        self.assertNotIn("Authorization", client.request.call_args.kwargs["headers"])
        response.read.assert_called_with(LIMIT+1)

    def test_cli_rejects_inline_credentials_without_echo(self):
        result = subprocess.run([sys.executable, "-m", "acc.github", "--current", "--token", "private-fixture"],
                                timeout=5, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(b"private-fixture", result.stdout + result.stderr)
