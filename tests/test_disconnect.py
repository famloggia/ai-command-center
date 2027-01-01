import unittest
from unittest.mock import patch

from acc.adapter import Event
from scripts import check_disconnect as drill


def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0


class DisconnectTests(unittest.TestCase):
    def setUp(self):
        for name, target in (("sync", "scripts.check_disconnect.Sync"),
                             ("execute", "acc.relay.execute")):
            mock = patch(target)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)
        self.execute.side_effect = marker
        self.issues = self.sync.return_value.read.return_value.issues = {
            i: dict(number=i, state="open" if i == 47 else "closed") for i in [46, 47, 77]}

    def test_disconnect_isolation(self):
        result = drill.run(lambda: None)
        self.assertEqual([c.args[0] for c in self.execute.call_args_list], [drill.A, drill.B])
        self.assertEqual(result["first"], "unconfirmed-review-required")
        self.assertEqual(result["second"], "confirmed")
        self.assertIsNone(result["measured_tokens"])
        self.assertFalse(result["accepted"])
        self.sync.return_value.read.assert_called_once_with()

    def test_backlog_change_prevents_dispatch(self):
        self.issues[47]["state"] = "closed"
        with self.assertRaises(RuntimeError):
            drill.run(lambda: None)
        self.execute.assert_not_called()

    def test_no_dispatch_if_offline(self):
        self.sync.return_value.read.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            drill.run(lambda: None)
        self.execute.assert_not_called()

    def test_denied_recheck(self):
        def deny():
            raise PermissionError
        with self.assertRaises(PermissionError):
            drill.run(deny)
        self.execute.assert_not_called()

    def test_worker_disconnect_is_not_missing_ack(self):
        self.execute.side_effect = ConnectionError
        with self.assertRaises((ConnectionError, RuntimeError)):
            drill.run(lambda: None)
        self.assertEqual(self.execute.call_count, 1)

    def test_missing_event_fails(self):
        self.execute.side_effect = lambda grant, emit: (Event(grant, "finish", False), 0)
        with self.assertRaises(RuntimeError):
            drill.run(lambda: None)
