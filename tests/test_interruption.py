import unittest
from unittest.mock import Mock, patch

from acc.subscription import Endpoint


class InterruptTests(unittest.TestCase):
    def setUp(self):
        self.wire = Mock()
        self.client = Endpoint(self.wire, Mock())
        self.client.thread = "temporary"
        self.client.gate = Mock()
        self.start = dict(id=1, result=dict(turn=dict(id="one")))
        self.ack = dict(id=2, result={})
        self.end = dict(method="turn/completed", params=dict(
            threadId="temporary", turn=dict(id="one", status="interrupted")))

    def test_terminal_first_and_exact_target(self):
        self.wire.receive.side_effect = [self.start, self.end, self.ack]
        self.client.interrupt_probe()
        self.wire.send.assert_called_with(dict(id=2, method="turn/interrupt",
                                              params=dict(threadId="temporary", turnId="one")))
        self.assertRaises(RuntimeError, self.client.interrupt_probe)

    def test_ack_alone_not_enough(self):
        self.wire.receive.side_effect = [self.start, self.ack, TimeoutError()]
        self.assertRaises(TimeoutError, self.client.interrupt_probe)

    def test_race_to_completion(self):
        self.end["params"]["turn"]["status"] = "completed"
        self.wire.receive.side_effect = [self.start, self.ack, self.end]
        self.assertRaises(RuntimeError, self.client.interrupt_probe)

    def test_wrong_turn(self):
        self.end["params"]["turn"]["id"] = "other"
        self.wire.receive.side_effect = [self.start, self.ack, self.end]
        self.assertRaises(RuntimeError, self.client.interrupt_probe)

    @patch.dict("os.environ", CODEX_THREAD_ID="temporary")
    def test_protect_current_developer(self):
        self.assertRaises(RuntimeError, self.client.interrupt_probe)
        self.wire.send.assert_not_called()

    def test_early_terminal_never_triggers_interrupt(self):
        self.wire.receive.side_effect = [self.end, self.start]
        self.assertRaises(RuntimeError, self.client.interrupt_probe)
        self.assertEqual(self.wire.send.call_count, 1)
