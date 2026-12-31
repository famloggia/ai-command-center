import subprocess
import sys
import tempfile
import unittest
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from acc.adapter import Event
from acc.collector import resume
from acc.journal import journal
from acc.sessions import connect
from scripts.check_sessions import A, B, deliver, frames, pilot


def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0


def check():
    pass


class SessionTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.run_marker = stack.enter_context(patch("acc.relay.execute", side_effect=marker))
        self.history = stack.enter_context(journal(self.root))
        self.other = stack.enter_context(journal(self.root))

    def test_pilot(self):
        pilot(self.root, check)
        self.assertEqual([c.args[0] for c in self.run_marker.call_args_list], [B, A])

    def test_cross_order_consumes_only_one_channel(self):
        a = connect(self.history, A, check)
        b = connect(self.history, B, check)
        with self.assertRaises(ValueError):
            deliver(a, B)
        with self.assertRaises(PermissionError):
            deliver(a, A)
        with self.assertRaises(PermissionError):
            connect(self.other, A, check)
        deliver(b, B)
        self.assertEqual(self.run_marker.call_count, 1)
        self.assertEqual(self.run_marker.call_args.args[0], B)

    def test_wrong_receipt_blocks_restart_only_for_pending_project(self):
        a = connect(self.history, A, check)
        with self.assertRaises(ValueError):
            a(frames(A, B).__next__, lambda _: None)
        fresh = replace(A, task_id="task_other", correlation_id="corr_other")
        with self.assertRaises(PermissionError):
            connect(self.other, fresh, check)
        deliver(connect(self.other, B, check), B)
        self.assertEqual(self.history.pending(A.session.project_id)[1], "result")

    def test_rotation_during_input_cannot_pollute_replacement(self):
        old = connect(self.history, A, check)
        replacement = []

        def read():
            replacement.append(connect(self.other, A, check))
            return next(frames(A, A))

        with self.assertRaises(PermissionError):
            old(read, lambda _: None)
        self.assertEqual(resume(self.history, A.session), [])
        self.run_marker.assert_not_called()
        deliver(replacement[0], A)

    def test_rotation_during_binding_prevents_dispatch(self):
        calls = []

        def rotate():
            calls.append(True)
            if len(calls) == 2:
                connect(self.other, replace(A, correlation_id="corr_new"), check)

        with self.assertRaises(PermissionError):
            deliver(connect(self.history, A, rotate), A)
        self.run_marker.assert_not_called()
        self.assertIsNone(self.history.pending(A.session.project_id))

    def test_failed_setup_preserves_existing_route(self):
        channel = connect(self.history, A, check)

        def denied():
            raise PermissionError

        with self.assertRaises(PermissionError):
            connect(self.other, A, denied)
        deliver(channel, A)

    def test_new_process_invalidates_only_old_project_route(self):
        old = connect(self.history, A, check)
        other = connect(self.history, B, check)
        subprocess.run([sys.executable, "-c", """
import sys
from pathlib import Path
from acc.journal import journal
from scripts.check_sessions import A, connect
with journal(Path(sys.argv[1])) as history:
    connect(history, A, lambda: None)
""", str(self.root)], check=True, timeout=10)
        with self.assertRaises(PermissionError):
            deliver(old, A)
        self.run_marker.assert_not_called()
        deliver(other, B)
