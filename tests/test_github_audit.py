import io
import json
import ssl
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from datetime import datetime, timedelta
from email.message import Message
from pathlib import Path
from unittest.mock import Mock, patch

from acc.github import AccessDenied, CURRENT, RateLimit, run
from acc.github_sync import Conflict, Sync, audit_output, emit

ISSUE = dict(id=11, number=1, title="private title", state="open", labels=[], milestone=None,
             url="https://api.github.com/repos/" + CURRENT.repository + "/issues/1")
NEXT = f'<https://api.github.com/repositories/{CURRENT.repository_id}/issues?page=2>; rel="next"'


class AuditTests(unittest.TestCase):
    def setUp(self):
        for name in ("verify", "request", "time.sleep"):
            mock = patch("acc.github_sync." + name)
            setattr(self, name.split(".")[-1], mock.start())
            self.addCleanup(mock.stop)
        self.sync = Sync(CURRENT)

    def test_disconnect_second_page_restarts_without_duplicate_or_stale_row(self):
        updated = dict(ISSUE, state="closed")
        self.request.side_effect = [([], ""), ([ISSUE], NEXT), ConnectionResetError(),
                                    ([], ""), ([updated], NEXT), ([updated], "")]
        snapshot = self.sync.read(retry_offline=True)
        self.assertEqual(list(snapshot.issues), [11])
        self.assertEqual(snapshot.issues[11]["state"], "closed")
        self.assertEqual(self.verify.call_count, 2)
        self.sleep.assert_called_once_with(1)
        self.assertEqual([(e.attempt, e.result) for e in self.sync.events],
                         [(1, "offline"), (2, "synced")])

    def test_retry_limit(self):
        self.verify.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            self.sync.read(retry_offline=True)
        self.assertEqual(len(self.sync.events), 2)
        self.assertEqual(self.verify.call_count, 2)
        self.request.assert_not_called()

    def test_manual_reconnect_by_default(self):
        self.verify.side_effect = [ConnectionError(), None, None]
        with self.assertRaises(ConnectionError):
            self.sync.read()
        self.request.side_effect = [([], ""), ([ISSUE], "")]
        self.assertEqual(self.sync.read(), self.sync.read())
        self.assertEqual([e.result for e in self.sync.events], ["offline", "synced", "cached"])
        self.sleep.assert_not_called()

    def test_retry_rechecks_authorization(self):
        guard = Mock(side_effect=[CURRENT, replace(CURRENT, repository_id=1)])
        sync = Sync(CURRENT, recheck=guard)
        self.verify.side_effect = ConnectionError()
        with self.assertRaises(AccessDenied):
            sync.read(retry_offline=True)
        self.verify.assert_called_once()
        self.assertEqual(sync.events[-1].result, "access_denied")

    def test_permission_change_on_reconnect(self):
        self.verify.side_effect = [None, AccessDenied()]
        self.request.side_effect = ConnectionError()
        with self.assertRaises(AccessDenied):
            self.sync.read(retry_offline=True)
        self.request.assert_called_once()

    def test_no_retry_for_quota_permission_tls_or_invalid_data(self):
        for error, result in [(RateLimit(), "rate_limited"), (AccessDenied(), "access_denied"),
                              (ssl.SSLCertVerificationError(), "failed"), (ValueError(), "failed")]:
            self.verify.side_effect = error
            with self.assertRaises(type(error)):
                self.sync.read(retry_offline=True)
            self.assertEqual(self.sync.events[-1].result, result)
        self.sleep.assert_not_called()

    def test_conflict_after_pagination_preserves_complete_cache(self):
        self.request.side_effect = [([], ""), ([ISSUE], ""), ([], ""), ([ISSUE], NEXT),
                                    ([dict(ISSUE, state="closed")], "")]
        before = self.sync.read()
        with self.assertRaises(Conflict):
            self.sync.read(refresh=True, retry_offline=True)
        self.assertEqual(self.sync.events[-1].result, "conflict")
        self.assertEqual(self.sync.read(), before)
        self.sleep.assert_not_called()

    def test_minimal_audit_only(self):
        sync = Sync(replace(CURRENT, account="reader", account_id=11), actor="workflow", audit=emit)
        self.request.side_effect = ConnectionError("private message")
        output = io.StringIO()
        with redirect_stderr(output), self.assertRaises(ConnectionError):
            sync.read("hidden_fixture")
        event = json.loads(output.getvalue())
        self.assertEqual(set(event), {"utc", "actor", "result", "attempt"})
        self.assertEqual(datetime.fromisoformat(event["utc"]).utcoffset(), timedelta())
        self.assertEqual((event["actor"], event["result"], event["attempt"]), ("workflow", "offline", 1))
        with self.assertRaises(ValueError):
            Sync(CURRENT, actor="private message")

    def test_private_cli_file_and_no_overwrite(self):
        self.request.side_effect = [([], ""), ([ISSUE], "")]
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "sync.jsonl"
            args = ["github", "--current", "--sync", "--audit-file", str(dest)]
            output = io.StringIO()
            with patch("sys.argv", args), patch("acc.github.project_directory"), redirect_stdout(output):
                run()
                before = dest.read_bytes()
                with self.assertRaises(SystemExit):
                    run()
            self.assertEqual(json.loads(output.getvalue())["issues"], 1)
            self.assertEqual(json.loads(before)["actor"], "cli")
            self.assertNotIn(b"private", before)
            self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
            self.assertEqual(dest.read_bytes(), before)
            self.verify.assert_called_once()

    def test_shared_directory_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "sync.jsonl"
            dest.parent.chmod(0o755)
            with self.assertRaises(ValueError), audit_output(dest):
                self.fail()
            self.assertFalse(dest.exists())

    def test_sink_error_never_replays_network(self):
        self.request.side_effect = [([], ""), ([ISSUE], "")]
        sync = Sync(CURRENT, audit=Mock(side_effect=ConnectionError()))
        with self.assertRaises(ConnectionError):
            sync.read(retry_offline=True)
        self.verify.assert_called_once()
        self.sleep.assert_not_called()


class TransportTests(unittest.TestCase):
    @patch("acc.github.http.client.HTTPSConnection")
    def test_denial_vs_rate_limit(self, connection):
        response = connection.return_value.getresponse.return_value.__enter__.return_value
        for code in (401, 403, 404, 429):
            response.status = code
            response.headers = Message()
            sync = Sync(CURRENT)
            with self.assertRaises(RateLimit if code == 429 else AccessDenied):
                sync.read(retry_offline=True)
            self.assertEqual(len(sync.events), 1)
        response.read.assert_not_called()
        self.assertEqual(connection.call_count, 4)
        self.assertTrue(all(call.args[0] == "GET" for call in connection.return_value.request.call_args_list))

    @patch("acc.github_sync.time.sleep")
    @patch("acc.github.http.client.HTTPSConnection")
    def test_cli_reconnect_uses_get_only(self, connection, sleep):
        repo = dict(id=CURRENT.repository_id, full_name=CURRENT.repository, visibility="public",
                    private=False, disabled=False, owner=dict(id=CURRENT.owner_id, login="famloggia"))

        def page(data, link=None):
            response = Mock(status=200, headers=Message())
            response.headers["Content-Type"] = "application/json"
            if link:
                response.headers["Link"] = link
            response.read.return_value = json.dumps(data).encode()
            return response

        client = connection.return_value
        client.getresponse.return_value.__enter__.side_effect = [
            page(repo), page([]), page([ISSUE], NEXT), ConnectionResetError(),
            page(repo), page([]), page([ISSUE], NEXT), page([ISSUE])]
        output, audit = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["github", "--current", "--sync", "--retry-offline"]), \
                patch("acc.github.project_directory"), redirect_stderr(audit), redirect_stdout(output):
            run()
        self.assertEqual(json.loads(output.getvalue())["issues"], 1)
        self.assertEqual([json.loads(line)["result"] for line in audit.getvalue().splitlines()],
                         ["offline", "synced"])
        self.assertEqual(client.request.call_count, 8)
        self.assertTrue(all(call.args[0] == "GET" for call in client.request.call_args_list))
        sleep.assert_called_once_with(1)
