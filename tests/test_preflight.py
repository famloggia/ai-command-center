"""Use the real Endpoint parser and cost checks over an in-memory wire."""
import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock, patch

from acc.adapter import Event
from acc.costs import CostDenied
from acc.subscription import Endpoint
from acc.journal import journal
from scripts import pilot_consent
from scripts import check_preflight as pilot

HEAD = "a" * 40
APPROVAL = f"rehearse {HEAD} Aurora Beacon one-developer two-turns-each included-only no-retry"


class Wire:
    root = "."

    def __init__(self, thread, alter):
        self.thread = thread
        self.alter = alter
        self.pending = []
        self.turns = self.gates = 0

    def send(self, message):
        method = message["method"]
        if method == "initialized":
            return
        result = {}
        if method == "account/read":
            result = dict(account=dict(type="chatgpt", planType="plus"))
        elif method == "account/rateLimits/read":
            self.gates += 1
            result = dict(ordinaryUsageAllowed=True, rateLimits=dict(
                planType="plus", spendControlReached=False,
                credits=dict(hasCredits=False, unlimited=False)))
            self.alter(self, result)
        elif method == "thread/start":
            result = dict(thread=dict(id=self.thread, ephemeral=True), cwd=self.root,
                          modelProvider="openai", sandbox=dict(type="readOnly", networkAccess=False))
        elif method == "turn/start":
            self.turns += 1
            turn = str(self.turns)
            result = dict(turn=dict(id=turn))
            prompt = message["params"]["input"][0]["text"]
            answer, _ = json.JSONDecoder().raw_decode(prompt[prompt.index("{"):])
            if self.turns == 2:
                del answer["phase"], answer["exitCode"]
                answer["action"] = "acknowledged"
            scope = dict(threadId=self.thread, turnId=turn)
            self.pending.extend([
                dict(method="thread/tokenUsage/updated", params=dict(
                    **scope, tokenUsage=dict(total=dict(inputTokens=8, outputTokens=3)))),
                dict(method="item/completed", params=dict(
                    **scope, item=dict(type="agentMessage", text=json.dumps(answer)))),
                dict(method="turn/completed", params=dict(
                    threadId=self.thread, turn=dict(id=turn, status="completed")))])
        elif method != "initialize":
            raise AssertionError(method)
        self.pending.insert(0, dict(id=message["id"], result=result))

    def receive(self, deadline):
        return self.pending.pop(0)


def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0


class PreflightTests(unittest.TestCase):
    def setUp(self):
        for name, target in (("revision", "scripts.check_preflight.revision"),
                             ("sync", "scripts.check_preflight.check_backlog"),
                             ("marker", "acc.relay.execute")):
            stub = patch(target)
            setattr(self, name, stub.start())
            self.addCleanup(stub.stop)
        self.revision.return_value = HEAD
        self.marker.side_effect = marker
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        home = self.root / "private"
        home.mkdir(mode=0o700)
        ledger = patch.object(pilot_consent, "journal", lambda: journal(home))
        ledger.start()
        self.addCleanup(ledger.stop)
        pilot_consent.register(HEAD, APPROVAL)
        self.check = Mock()
        self.wires = [Wire(name, lambda *_: None) for name in ("left", "right")]
        self.opened = 0

    @contextmanager
    def fixture(self, authorize):
        wire = self.wires[self.opened]
        self.opened += 1
        client = Endpoint(wire, authorize)
        client.open()
        yield client

    def pilot(self, approval=APPROVAL):
        return pilot.rehearse(self.check, approval, self.root, self.fixture)

    def test_cli_rejects_live_switch_before_binding(self):
        with patch("sys.argv", ["preflight", "--live"]), patch.object(pilot, "bound") as bind:
            self.assertRaises(SystemExit, pilot.main)
            bind.assert_not_called()

    def test_preflight_has_no_dispatch(self):
        report = pilot.inspect(self.check)
        self.assertFalse(report["live_enabled"])
        self.assertEqual(report["model_turns_started"], 0)
        self.marker.assert_not_called()

    def test_two_fresh_threads_and_no_repeat(self):
        result = self.pilot()
        self.assertEqual(result["receipts"], 2)
        self.assertFalse(result["accepted"])
        self.assertEqual([w.turns for w in self.wires], [2, 2])
        self.assertEqual([w.gates for w in self.wires], [5, 5])
        self.assertRaises(PermissionError, self.pilot)
        self.assertEqual(self.marker.call_count, 2)

    def test_absent_stale_or_wider_decision(self):
        for decision in (None, True, APPROVAL.replace(HEAD, "b"*40), APPROVAL + " retry"):
            self.assertRaises(PermissionError, self.pilot, decision)
        self.assertEqual(self.opened, 0)

    def test_unavailable_sync(self):
        self.sync.side_effect = ConnectionError
        self.assertRaises(ConnectionError, self.pilot)
        self.assertEqual(self.opened, 0)

    def test_revision_changed_before_dispatch(self):
        self.revision.side_effect = [HEAD, HEAD, "b"*40]
        self.assertRaises(RuntimeError, self.pilot)
        self.assertEqual(self.opened, 0)

    def test_possible_credit_fallback(self):
        self.wires[0].alter = lambda w, r: r["rateLimits"]["credits"].update(hasCredits=True)
        self.assertRaises(CostDenied, self.pilot)
        self.assertRaises(PermissionError, self.pilot)
        self.assertEqual(self.wires[0].turns, 0)
        self.assertEqual(self.opened, 1)

    def test_revocation_after_order_withholds_marker(self):
        self.wires[0].alter = lambda w, r: r.update(ordinaryUsageAllowed=w.gates < 3)
        self.assertRaises(CostDenied, self.pilot)
        self.marker.assert_not_called()
        self.assertEqual(self.wires[0].turns, 1)
        self.assertEqual(self.opened, 1)

    def test_exhaustion_before_ack_stops_second_project(self):
        def exhaust(wire, response):
            if wire.gates == 4:
                response["rateLimits"]["primary"] = dict(usedPercent=100)
        self.wires[0].alter = exhaust
        self.assertRaises(CostDenied, self.pilot)
        self.marker.assert_called_once()
        self.assertEqual(self.wires[0].turns, 1)
        self.assertEqual(self.opened, 1)

    def test_incomplete_receipt_stops_second_project(self):
        original = self.wires[0].send

        def omit(message):
            original(message)
            if message["method"] == "turn/start":
                self.wires[0].pending.pop(1)
        self.wires[0].send = omit
        self.assertRaises(RuntimeError, self.pilot)
        self.assertEqual(self.opened, 1)

    def test_reused_thread_cannot_start_beacon(self):
        self.wires[1].thread = self.wires[0].thread
        self.assertRaises(RuntimeError, self.pilot)
        self.assertEqual(self.wires[1].turns, 0)

    def test_second_project_needs_fresh_permission(self):
        self.wires[1].alter = lambda w, r: r.pop("ordinaryUsageAllowed")
        self.assertRaises(CostDenied, self.pilot)
        self.assertEqual([w.turns for w in self.wires], [2, 0])

    def test_account_changed_before_second_thread(self):
        def changed(account=None):
            if account is not None and self.opened == 2:
                raise PermissionError
        self.check.side_effect = changed
        self.assertRaises(PermissionError, self.pilot)
        self.assertEqual([w.turns for w in self.wires], [2, 0])

    def test_disconnect_after_marker_consumes_rehearsal(self):
        def disconnect(wire, response):
            if wire.gates == 5:
                raise ConnectionError
        self.wires[0].alter = disconnect
        self.assertRaises(ConnectionError, self.pilot)
        self.assertRaises(PermissionError, self.pilot)
        self.assertEqual(self.opened, 1)
        self.marker.assert_called_once()

    def test_new_workspace_after_success_does_not_restore_decision(self):
        self.pilot()
        self.root = self.root / "different"
        self.root.mkdir()
        self.assertRaises(PermissionError, self.pilot)
        self.assertFalse((self.root / "pilot").exists())
        self.assertEqual(self.opened, 2)

    def test_setup_failure_after_claim_is_final(self):
        (self.root / "pilot").mkdir()
        self.assertRaises(FileExistsError, self.pilot)
        self.root = self.root / "different"
        self.root.mkdir()
        self.assertRaises(PermissionError, self.pilot)
        self.assertEqual(self.opened, 0)

    def test_failure_before_claim_preserves_decision(self):
        self.sync.side_effect = ConnectionError
        self.assertRaises(ConnectionError, self.pilot)
        self.sync.side_effect = None
        self.assertEqual(self.pilot()["receipts"], 2)

    def test_missing_record_cannot_open_transport(self):
        other = "b" * 40
        self.revision.return_value = other
        self.assertRaises(PermissionError, self.pilot, APPROVAL.replace(HEAD, other))
        self.assertEqual(self.opened, 0)
