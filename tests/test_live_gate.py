"""No owner dialog, current account, actual transport or persistent user state."""
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import contextmanager, nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from acc.journal import journal
from acc.subscription import Endpoint
from scripts import check_preflight as pilot
from scripts import live_pilot as live
from scripts import pilot_consent as consent
from test_preflight import APPROVAL, HEAD, Wire, marker


class LiveGateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.check = Mock()
        self.wires = [Wire(item, lambda *_: None) for item in ("first", "second")]
        self.opened = 0

        def stub(target, name, **options):
            item = patch.object(target, name, **options)
            self.addCleanup(item.stop)
            return item.start()

        stub(live.sys, "stderr", new=io.StringIO())
        self.lock = stub(live, "bound", return_value=nullcontext(self.check))
        self.native = stub(live.subprocess, "run")
        self.native.return_value.stdout = consent.live_reason(HEAD).encode()
        self.git = stub(live.subprocess, "check_output",
                        side_effect=lambda args, **kw: "refs/heads/main" if args[1] == "symbolic-ref" else HEAD)
        stub(pilot, "revision", return_value=HEAD)
        stub(pilot, "check_backlog")
        stub(live, "journal", side_effect=lambda: journal(self.home))
        stub(consent, "journal", side_effect=lambda: journal(self.home))
        stub(live, "endpoint", side_effect=self.fixture)
        from acc import relay
        self.marker = stub(relay, "execute", side_effect=marker)

    @contextmanager
    def fixture(self, authorize):
        # A separate read-only connection must already see a durable spent row.
        with journal(self.home, readonly=True) as history:
            self.assertEqual(history.db.execute(
                "SELECT count(*) FROM pilot_consent_v1 WHERE spent=1").fetchone(), (1,))
        wire = self.wires[self.opened]
        self.opened += 1
        client = Endpoint(wire, authorize)
        client.open()
        yield client

    def test_explicit_revision_and_terminal_required(self):
        for args, tty in (([], True), (["--live", APPROVAL], True),
                          (["--live", HEAD, "retry"], True), (["--live", HEAD], False)):
            with patch.object(live.sys, "argv", ["pilot"] + args), patch.object(
                    live.sys, "stdin", Mock(isatty=Mock(return_value=tty))):
                self.assertRaises(SystemExit, live.main)
        self.lock.assert_not_called()
        self.native.assert_not_called()

    def test_main_and_tracking_revision_required(self):
        for answers in (["refs/heads/other"], ["refs/heads/main", "b"*40]):
            self.git.side_effect = answers
            self.assertRaises(RuntimeError, live._launch, HEAD)
        self.native.assert_not_called()

    def test_changed_main_after_dialog(self):
        self.git.side_effect = ["refs/heads/main", HEAD, "refs/heads/main", "b"*40]
        self.assertRaises(RuntimeError, live._launch, HEAD)
        self.native.assert_called_once()
        live.journal.assert_not_called()
        self.assertEqual(self.opened, 0)

    def test_rehearsal_cannot_use_subscription_factory(self):
        self.assertRaises(PermissionError, pilot.rehearse, self.check, APPROVAL,
                          self.home, pilot.endpoint)

    def test_rehearsal_decision_cannot_replace_owner_confirmation(self):
        consent.register(HEAD, APPROVAL)
        for invalid in (b"", APPROVAL.encode(), consent.live_reason("b"*40).encode()):
            self.native.return_value.stdout = invalid
            self.assertRaises(RuntimeError, live._launch, HEAD)
        self.assertEqual(self.opened, 0)
        live.journal.assert_not_called()
        consent.consume(HEAD, APPROVAL)

    def test_denial_and_timeout_never_claim(self):
        for exc in (subprocess.CalledProcessError(1, "fixture"),
                    subprocess.TimeoutExpired("fixture", 90), FileNotFoundError()):
            self.native.side_effect = exc
            self.assertRaises(type(exc), live._launch, HEAD)
        live.journal.assert_not_called()
        self.assertEqual(self.opened, 0)

    def test_distinct_scopes_one_commit_before_transport(self):
        consent.register(HEAD, APPROVAL)
        report = live._launch(HEAD)
        self.assertEqual(self.native.call_args.args[0][-1], consent.live_reason(HEAD))
        self.assertTrue(self.native.call_args.kwargs["check"])
        self.assertEqual(self.native.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual([w.turns for w in self.wires], [2, 2])
        self.assertEqual(report["receipt_count"], 2)
        self.assertFalse(report["accepted"])
        self.assertEqual([item["events"] for item in report["coverage"]], [6, 6])
        for raw in ("task_", "corr_", "run_", "thread", str(self.home)):
            self.assertNotIn(raw, json.dumps(report))
        consent.consume(HEAD, APPROVAL)
        self.assertRaises(PermissionError, live._launch, HEAD)
        self.assertEqual(self.opened, 2)

    def test_disconnect_spends_authorization(self):
        self.wires[0].alter = Mock(side_effect=ConnectionError)
        self.assertRaises(ConnectionError, live._launch, HEAD)
        self.assertRaises(PermissionError, live._launch, HEAD)
        self.assertEqual(self.opened, 1)
        self.marker.assert_not_called()

    def test_no_paid_fallback_or_second_project(self):
        self.wires[0].alter = lambda wire, response: response.update(ordinaryUsageAllowed=False)
        self.assertRaises(RuntimeError, live._launch, HEAD)
        self.assertEqual(self.opened, 1)
        self.assertEqual(self.wires[0].turns, 0)

    def test_storage_failure_prevents_open(self):
        live.journal.side_effect = PermissionError
        self.assertRaises(PermissionError, live._launch, HEAD)
        self.assertEqual(self.opened, 0)

    def test_altered_scope_rejected_by_ledger(self):
        with journal(self.home) as history:
            for reason in (None, APPROVAL, consent.live_reason(HEAD) + " retry"):
                self.assertRaises(PermissionError, consent.claim_live, history, HEAD, reason)

    def test_timeout_identifies_stage_without_claim_or_private_text(self):
        from contextlib import redirect_stderr
        self.native.side_effect = subprocess.TimeoutExpired("private-data", 90)
        trace = io.StringIO()
        with redirect_stderr(trace):
            self.assertRaises(subprocess.TimeoutExpired, live._launch, HEAD)
        self.assertEqual(trace.getvalue().splitlines()[-2:],
                         ["ACC-047 macOS-confirmation (90s)", "STOP macOS timeout"])
        self.assertNotIn("private-data", trace.getvalue())
        live.journal.assert_not_called()
        self.assertEqual(self.opened, 0)
