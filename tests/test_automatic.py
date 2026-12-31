import json
import tempfile
from pathlib import Path
from contextlib import ExitStack
from acc.bridge import DEMO
from acc.journal import journal
import unittest
from unittest.mock import Mock, patch

from acc.adapter import Event
from acc.automatic import main, run
from acc.bridge import Bridge


class AutomaticTests(unittest.TestCase):
    def setUp(self):
        self.dispatch = Mock(side_effect=lambda grant: (Event(grant, "finish", False), 0))
        patcher = patch("acc.automatic.exchange", side_effect=self.exchange)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = Mock(thread="fixture", usage={})
        self.recheck = Mock()
        self.messages = []
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.history = stack.enter_context(journal(self.home))

    def exchange(self, *args):
        from acc.relay import exchange
        exchange(*args, factory=lambda grant: Bridge(grant, self.dispatch))

    def test_delivery_without_stdin(self):
        def answer(prompt):
            obj, _ = json.JSONDecoder().raw_decode(prompt[prompt.index("{"):])
            if "phase" in obj:
                self.assertEqual(obj.pop("phase"), "finish")
                self.assertEqual(obj.pop("exitCode"), 0)
                obj["action"] = "acknowledged"
            return obj

        self.client.ask.side_effect = answer
        run(self.client, self.recheck, self.messages.append, self.history)
        self.assertEqual(self.client.ask.call_count, 2)
        self.assertEqual(self.recheck.call_count, 3)
        self.assertEqual(self.dispatch.call_count, 1)
        with journal(self.home) as reopened:
            self.assertIsNone(reopened.pending(DEMO.session.project_id))
            self.assertRaises(PermissionError, reopened.reserve, self.dispatch.call_args.args[0])
        self.assertTrue(self.messages[-1].startswith("PASS"))
        self.assertNotIn("corr_", str(self.messages))

    def test_bad_order_never_dispatches(self):
        self.client.ask.return_value = {"action": "execute"}
        self.assertRaises(ValueError, run, self.client, self.recheck, self.messages.append, self.history)
        self.dispatch.assert_not_called()

    def test_lost_receipt_no_retry(self):
        def answer(prompt):
            if "exitCode" in prompt:
                raise TimeoutError
            return json.loads(prompt[prompt.index("{"):])

        self.client.ask.side_effect = answer
        self.assertRaises(TimeoutError, run, self.client, self.recheck, self.messages.append, self.history)
        self.assertEqual(self.dispatch.call_count, 1)
        with journal(self.home) as reopened:
            self.assertEqual(reopened.pending(DEMO.session.project_id), (1, "result"))
            self.assertRaises(PermissionError, run, self.client, self.recheck,
                              self.messages.append, reopened)
        self.assertEqual(self.client.ask.call_count, 2)
        self.dispatch.assert_called_once()
        self.assertFalse(any(m.startswith("PASS") for m in self.messages))

    def test_reject_extra_arguments(self):
        with patch("sys.argv", ["relay", "--demo", "extra"]), patch("acc.automatic.bound") as guard:
            self.assertRaises(SystemExit, main)
            guard.assert_not_called()

    def test_disconnect_after_reservation_stops_new_order(self):
        def dispatch(grant):
            with journal(self.home) as reopened:
                self.assertEqual(reopened.pending(grant.session.project_id), (1, "dispatching"))
            raise BrokenPipeError

        self.dispatch.side_effect = dispatch
        self.client.ask.side_effect = lambda prompt: json.loads(prompt[prompt.index("{"):])
        self.assertRaises(RuntimeError, run, self.client, self.recheck, self.messages.append, self.history)
        with journal(self.home) as reopened:
            self.assertRaises(PermissionError, run, self.client, self.recheck,
                              self.messages.append, reopened)
        self.dispatch.assert_called_once()
        self.client.ask.assert_called_once()

    def test_failed_reservation_never_dispatches(self):
        self.client.ask.side_effect = lambda prompt: json.loads(prompt[prompt.index("{"):])
        with patch.object(self.history, "reserve", side_effect=OSError):
            self.assertRaises(OSError, run, self.client, self.recheck, self.messages.append, self.history)
        self.dispatch.assert_not_called()
