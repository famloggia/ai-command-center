import json
import unittest
from dataclasses import replace
from email.message import Message
from unittest.mock import Mock, patch

from acc.github import Mapping, RateLimit
from acc.github_sync import Snapshot
from acc.progress import STATES
from acc.workflow import approve, main, observe, propose, reconcile

M = Mapping("project_sample", "demo/sample", 111, 222, "private", "reader", 333)
ISSUE = dict(id=55, number=7, state="open", updated_at="first")
PATH = "/repos/demo/sample/issues/7"
URL = "https://api.github.com" + PATH


def snapshot(state="DOING", updated="original"):
    return Snapshot({55: dict(ISSUE, state="closed" if state == "DONE" else "open")}, {},
                    {55: {3: ("Status", {"name": state})}}, True,
                    {("issue", 55): "first", ("item", 55): (99, updated)})


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        for name in ("Sync", "get", "http.client.HTTPSConnection"):
            mock = patch("acc.workflow." + name)
            setattr(self, name.split(".")[-1], mock.start())
            self.addCleanup(mock.stop)
        self.read = self.Sync.return_value.read
        self.read.side_effect = [snapshot(), snapshot(), snapshot()]
        self.confirm = Mock(return_value=True)
        self.load = Mock(return_value=M)
        self.client = self.HTTPSConnection.return_value
        self.response = self.client.getresponse.return_value.__enter__.return_value
        self.response.status = 201
        self.response.headers = Message()
        self.response.headers["Content-Type"] = "application/json"
        self.response.read.return_value = json.dumps(dict(id=23, issue_url=URL)).encode()
        self.get.side_effect = [ISSUE, dict(id=23, issue_url=URL, user=dict(id=333),
                                            body=self.comment())]

    def comment(self):
        return "Workflow proposal only · DOING → VERIFY. Requires review. No status change or acceptance."

    def send(self):
        return propose(M, 1, 3, 7, "VERIFY", "fixture", confirm=self.confirm, recheck=self.load)

    def test_exact_status_mapping(self):
        self.assertEqual(len(STATES), 7)
        for state in STATES:
            current = observe(snapshot(state), 7, 3)
            self.assertEqual(current.state, state)
            self.assertEqual(reconcile(current, current, state), "aligned")

    def test_missing_or_unrecognized_status(self):
        for field in ("unknown", "doing", "DONE "):
            with self.assertRaises(ValueError):
                observe(snapshot(field), 7, 3)
        with self.assertRaises(KeyError):
            observe(snapshot(), 7, 4)
        with self.assertRaises(ValueError):
            observe(snapshot(updated=None), 7, 3)

    def test_closure_does_not_infer_done(self):
        before = observe(snapshot(), 7, 3)
        for row in (replace(before, closed=True), replace(before, state="DONE"),
                    replace(before, item_id=44), replace(before, issue_id=66)):
            self.assertEqual(reconcile(before, row, "DONE"), "conflict")

    def test_default_preview(self):
        self.assertEqual(propose(M, 1, 3, 7, "VERIFY", "fixture"), "preview " + self.comment())
        self.HTTPSConnection.assert_not_called()

    def test_denial_and_non_boolean(self):
        self.confirm.return_value = 1
        self.assertEqual(self.send(), "declined")
        self.get.assert_not_called()
        self.HTTPSConnection.assert_not_called()

    def test_revoked_catalog(self):
        self.load.side_effect = [M, replace(M, account_id=334)]
        with self.assertRaises(ValueError):
            self.send()
        self.HTTPSConnection.assert_not_called()

    def test_changed_board_same_status(self):
        self.read.side_effect = [snapshot(), snapshot(updated="newer")]
        self.assertEqual(self.send(), "conflict")
        self.HTTPSConnection.assert_not_called()

    def test_already_applied_during_confirmation(self):
        self.read.side_effect = [snapshot(), snapshot("VERIFY")]
        self.assertEqual(self.send(), "aligned")
        self.HTTPSConnection.assert_not_called()

    def test_concurrent_issue_edit(self):
        self.get.side_effect = [dict(ISSUE, updated_at="later")]
        self.assertEqual(self.send(), "conflict")
        self.HTTPSConnection.assert_not_called()

    def test_single_append_verified(self):
        self.assertEqual(self.send(), "comment verified, transition pending")
        self.confirm.assert_called_once_with(M, 1, 3, 7, self.comment())
        self.HTTPSConnection.assert_called_once_with("api.github.com", timeout=10)
        self.assertEqual(self.client.request.call_count, 1)
        self.assertEqual(self.client.request.call_args.args, ("POST", PATH + "/comments"))
        self.assertEqual(json.loads(self.client.request.call_args.kwargs["body"]), {"body": self.comment()})
        self.assertEqual(self.get.call_args.args[0], "/repos/demo/sample/issues/comments/23")
        self.assertEqual(self.read.call_count, 3)
        self.assertTrue(all(call.kwargs["refresh"] for call in self.read.call_args_list))

    def test_post_race_is_reported(self):
        self.read.side_effect = [snapshot(), snapshot(), snapshot("BLOCKED")]
        self.assertIn("review required", self.send())
        self.assertEqual(self.client.request.call_count, 1)

    def test_redirect_failure_and_no_retry(self):
        self.response.status = 307
        with self.assertRaises(ValueError):
            self.send()
        self.assertEqual(self.client.request.call_count, 1)

    def test_unconfirmed_receipt(self):
        self.get.side_effect = [ISSUE, dict(id=23, issue_url=URL, user=dict(id=333), body="edited")]
        with self.assertRaises(ValueError):
            self.send()
        self.assertEqual(self.client.request.call_count, 1)

    def test_rate_limit(self):
        self.response.status = 429
        with self.assertRaises(RateLimit):
            self.send()
        self.assertEqual(self.client.request.call_count, 1)

    @patch("sys.stdin.isatty", return_value=False)
    def test_no_noninteractive_approval(self, tty):
        with self.assertRaises(ValueError):
            approve(M, 1, 3, 7, self.comment())

    @patch("sys.argv", ["workflow", "--approval", "sample", "--project", "1",
                        "--field", "3", "--issue", "7", "--target", "VERIFY"])
    @patch("acc.workflow.registered", return_value=M)
    @patch("sys.stdin.isatty", return_value=True)
    @patch("sys.stdout.isatty", return_value=True)
    @patch("acc.workflow.getpass.getpass", return_value="hidden_fixture")
    @patch("builtins.print")
    def test_cli_preview(self, output, *args):
        main()
        output.assert_called_once_with("preview " + self.comment())
        self.HTTPSConnection.assert_not_called()
