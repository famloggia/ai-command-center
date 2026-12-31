import unittest
from dataclasses import replace
from email.message import Message
from unittest.mock import patch

from acc.github import CURRENT, RateLimit, request, run
from acc.github_sync import Sync
from acc.workflow import observe

M = dict(id=45, number=1, title="Milestone", state="closed")
I = dict(id=100, number=2, title="Sample", state="open", milestone=M,
         labels=[{"name": "A"}, {"name": "A"}],
         url="https://api.github.com/repos/" + CURRENT.repository + "/issues/2")
NEXT = f'<https://api.github.com/repositories/{CURRENT.repository_id}/issues?after=abc%3D&page=2>; rel="next"'
ACCOUNT = replace(CURRENT, account="reader", account_id=12)


class SyncTests(unittest.TestCase):
    def setUp(self):
        verify = patch("acc.github_sync.verify")
        fetch = patch("acc.github_sync.request")
        self.verify = verify.start()
        self.fetch = fetch.start()
        self.addCleanup(verify.stop)
        self.addCleanup(fetch.stop)
        self.sync = Sync(CURRENT)

    def test_numeric_pagination_replay_and_pull_request_filter(self):
        self.fetch.side_effect = [([M], ""), ([I, dict(id=200, pull_request={})], NEXT), ([I], "")]
        result = self.sync.read()
        self.assertEqual(result.summary(), dict(issues=1, closed=0, milestones=1, labeled=1, project_items=None))
        self.assertEqual(result.issues[100]["labels"], ["A"])
        self.assertEqual(result.milestones[45]["number"], 1)
        self.assertIn("page=2&after=abc%3D", self.fetch.call_args.args[0])

    def test_refresh_replaces_snapshot_and_isolates_cache(self):
        self.fetch.side_effect = [([M], ""), ([I], ""), ([M], ""), ([dict(I, state="closed")], ""),
                                  ([], ""), ([], "")]
        first = self.sync.read()
        first.issues.clear()
        self.assertEqual(self.sync.read().issues[100]["state"], "open")
        self.assertEqual(self.sync.read(refresh=True).summary()["closed"], 1)
        self.assertEqual(self.sync.read(refresh=True).issues, {})
        self.assertEqual(self.verify.call_count, 4)

    def test_expiry(self):
        self.fetch.side_effect = [([M], ""), ([I], ""), ([], ""), ([], "")]
        with patch("acc.github_sync.time.monotonic", side_effect=[10, 70, 71]):
            self.sync.read()
            self.assertFalse(self.sync.read().issues)

    def test_incomplete_refresh_preserves_cache_and_reports_failure(self):
        self.fetch.side_effect = [([M], ""), ([I], ""), ([], ""), RateLimit()]
        self.sync.read()
        with self.assertRaises(RateLimit):
            self.sync.read(refresh=True)
        self.assertEqual(self.sync.read().summary()["issues"], 1)
        self.verify.side_effect = ValueError()
        with self.assertRaises(ValueError):
            self.sync.read()

    def test_conflicts_and_invalid_associations(self):
        for batch in ([I, dict(I, state="closed")], [I, dict(I, id=22)],
                      [dict(I, milestone={"id": 9})], [dict(I, url="other")]):
            self.fetch.side_effect = [([M], ""), (batch, "")]
            with self.assertRaises(ValueError):
                self.sync.read()

    def test_unsafe_or_repeated_link(self):
        for link in (NEXT.replace("api.github.com", "example.invalid"),
                     NEXT.replace(str(CURRENT.repository_id), "1"), NEXT.replace("page=2", "page=4"), NEXT):
            self.fetch.side_effect = [([M], ""), ([I], link), ([I], link)]
            with self.assertRaises(ValueError):
                self.sync.read()

    def test_milestone_page(self):
        link = f'<https://api.github.com/repos/{CURRENT.repository}/milestones?page=2>; rel="next"'
        self.fetch.side_effect = [([], link), ([M], ""), ([I], "")]
        self.assertIn(45, self.sync.read().milestones)

    def test_project_scope(self):
        for args in ((CURRENT, 1, (3,)), (ACCOUNT, 1, ()), (ACCOUNT, 1, (3, 3)),
                     (ACCOUNT, None, (2,)), (ACCOUNT, -1, (2,))):
            with self.assertRaises(ValueError):
                Sync(*args)

    def test_authorized_project_cursor_filter_and_no_private_reuse(self):
        sync = Sync(ACCOUNT, 1, (8,))
        item = dict(id=77, content_type="Issue", content=I,
                    fields=[dict(id=8, name="Status", value={"name": "TODO"}), dict(id=9)])
        link = '<https://api.github.com/users/famloggia/projectsV2/1/items?after=next>; rel="next"'
        self.fetch.side_effect = [([M], ""), ([I], ""), ([item], link),
                                  ([item, dict(item, content={"id": 201}), dict(item, archived_at="date")], ""),
                                  ([], ""), ([], ""), ([], "")]
        result = sync.read("fixture")
        self.assertEqual(result.fields, {100: {8: ("Status", {"name": "TODO"})}})
        self.assertIn("fields=8&per_page=20&after=next", self.fetch.call_args.args[0])
        self.assertFalse(sync.read("fixture").fields)

    def test_workflow_observes_revisions_from_full_sync(self):
        item = dict(id=77, content_type="Issue", content=I, updated_at="board-rev",
                    fields=[dict(id=8, name="Status", value={"name": "VERIFY"})])
        self.fetch.side_effect = [([M], ""), ([dict(I, updated_at="issue-rev")], ""), ([item], "")]
        snapshot = Sync(ACCOUNT, 1, (8,)).read("fixture")
        row = observe(snapshot, 2, 8)
        self.assertEqual((row.item_id, row.issue_revision, row.item_revision, row.state),
                         (77, "issue-rev", "board-rev", "VERIFY"))

    def test_cli_rate_limit_distinct(self):
        self.verify.side_effect = RateLimit()
        with patch("sys.argv", ["github", "--current", "--sync"]), patch("acc.github.project_directory"), \
                patch("sys.stderr"):
            with self.assertRaisesRegex(SystemExit, "rate limit"):
                run()

    @patch("acc.github.http.client.HTTPSConnection")
    def test_rate_limit_headers(self, connection):
        response = connection.return_value.getresponse.return_value.__enter__.return_value
        for status, header in [(429, "Retry-After"), (403, "X-RateLimit-Remaining"), (403, "Retry-After")]:
            response.status = status
            response.headers = Message()
            response.headers[header] = "0"
            with self.assertRaises(RateLimit):
                request("/user", None)
        response.read.assert_not_called()
