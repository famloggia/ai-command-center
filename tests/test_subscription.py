import unittest
from unittest.mock import Mock

from acc.subscription import Endpoint


class EndpointTests(unittest.TestCase):
    def setUp(self):
        self.wire = Mock()
        self.client = Endpoint(self.wire)
        self.client.thread = "fixture"
        self.client.gate = Mock()
        self.start = dict(id=1, result=dict(turn=dict(id="one")))
        self.answer = dict(method="item/completed", params=dict(
            threadId="fixture", turnId="one", item=dict(type="agentMessage", text='{"ok":true}')))
        self.end = dict(method="turn/completed", params=dict(
            threadId="fixture", turn=dict(id="one", status="completed")))

    def test_completed_and_bounded(self):
        self.wire.receive.side_effect = [self.start, self.answer, self.end]
        self.assertEqual(self.client.ask("fixture"), {"ok": True})
        self.client.calls = 2
        self.assertRaises(RuntimeError, self.client.ask, "fixture")
        self.assertEqual(self.wire.send.call_count, 1)

    def test_gate_before_inference(self):
        self.client.gate.side_effect = RuntimeError
        self.assertRaises(RuntimeError, self.client.ask, "fixture")
        self.wire.send.assert_not_called()

    def test_other_thread(self):
        self.answer["params"]["threadId"] = "other"
        self.wire.receive.side_effect = [self.start, self.answer]
        self.assertRaises(RuntimeError, self.client.ask, "fixture")

    def test_interrupted_after_text(self):
        self.end["params"]["turn"]["status"] = "interrupted"
        self.wire.receive.side_effect = [self.start, self.answer, self.end]
        self.assertRaises(RuntimeError, self.client.ask, "fixture")

    def test_reject_tool_request(self):
        self.wire.receive.side_effect = [self.start, dict(id=5, method="command/requestApproval")]
        self.assertRaises(RuntimeError, self.client.ask, "fixture")

    def test_duplicate_fields(self):
        self.answer["params"]["item"]["text"] = '{"ok":true,"ok":false}'
        self.wire.receive.side_effect = [self.start, self.answer]
        self.assertRaises(ValueError, self.client.ask, "fixture")

    def test_early_answer_and_terminal_are_preserved(self):
        self.wire.receive.side_effect = [self.answer, self.end, self.start]
        self.assertEqual(self.client.ask("fixture"), {"ok": True})

    def test_disconnect_retires_connection(self):
        self.wire.receive.side_effect = [self.start, BrokenPipeError()]
        self.assertRaises(BrokenPipeError, self.client.ask, "fixture")
        self.assertRaises(RuntimeError, self.client.ask, "fixture")
        self.assertEqual(self.wire.send.call_count, 1)

    def test_events_are_bounded(self):
        self.wire.receive.side_effect = [self.answer] * 33
        self.assertRaises(RuntimeError, self.client.ask, "fixture")

    def test_turn_reuse_fails(self):
        self.wire.receive.side_effect = [self.start, self.answer, self.end, dict(self.start, id=2)]
        self.client.ask("fixture")
        self.assertRaises(RuntimeError, self.client.ask, "fixture")
