from dataclasses import replace
import io
import json
import unittest
from unittest.mock import Mock, patch

from acc.adapter import Event
from acc.bridge import Bridge, DEMO
from acc.permissions import MarkerPermissions
from acc.relay import exchange, receive


class RelayTests(unittest.TestCase):
    def setUp(self):
        scope = dict(project="project_demo", task="task_demo", correlation="corr_demo")
        self.request = dict(scope, action="run_marker")
        self.ack = dict(scope, action="acknowledged")
        self.dispatch = Mock(return_value=(Event(DEMO, "finish", False), 0))
        self.output = []
        self.preflight = Mock()

    def relay(self, first, last):
        exchange(DEMO, self.preflight, MarkerPermissions([(DEMO, self.preflight)]), Mock(),
                 iter([first, last]).__next__, self.output.append,
                 lambda grant: Bridge(grant, self.dispatch))

    def test_round_trip(self):
        self.relay(self.request, self.ack)
        self.dispatch.assert_called_once_with(DEMO)
        self.assertEqual(self.preflight.call_count, 3)
        self.assertEqual(len(self.output), 2)
        self.assertIn('"exitCode": 0', self.output[1])
        self.assertNotIn("session_demo", str(self.output))

    def test_deny_other_scope_and_extra_arguments(self):
        for key in ["project", "task", "correlation", "command", "action"]:
            self.assertRaises(ValueError, self.relay, dict(self.request, **{key: "other"}), self.ack)
        self.dispatch.assert_not_called()

    def test_changed_binding_stops_dispatch(self):
        self.preflight.side_effect = RuntimeError
        self.assertRaises(RuntimeError, self.relay, self.request, self.ack)
        self.dispatch.assert_not_called()

    def test_wrong_ack_never_retries(self):
        self.assertRaises(ValueError, self.relay, self.request, dict(self.ack, correlation="old"))
        self.dispatch.assert_called_once_with(DEMO)

    def test_failed_command_no_success_prompt(self):
        self.dispatch.return_value = (Event(DEMO, "fail", False), 1)
        self.assertRaises(RuntimeError, self.relay, self.request, self.ack)
        self.assertEqual(len(self.output), 1)

    def test_timeout_and_malformed_input(self):
        self.assertRaises(TimeoutError, receive, 0)
        for text in ['{"id":1,"id":2}\n', 'x'*1025, '']:
            with patch("acc.relay.select.select", return_value=([1], [], [])), \
                    patch("acc.relay.sys.stdin", io.StringIO(text)):
                self.assertRaises(ValueError, receive, float("inf"))

    def test_revocation_after_dispatch_withholds_result(self):
        self.preflight.side_effect = [None, RuntimeError]
        self.assertRaises(RuntimeError, self.relay, self.request, self.ack)
        self.dispatch.assert_called_once_with(DEMO)
        self.assertEqual(len(self.output), 1)
        self.assertNotIn("exitCode", self.output[0])

    def test_revocation_during_receipt_cannot_confirm_success(self):
        self.preflight.side_effect = [None, None, RuntimeError]
        self.assertRaises(RuntimeError, self.relay, self.request, self.ack)
        self.dispatch.assert_called_once_with(DEMO)
        self.assertEqual(len(self.output), 2)

    def test_projects_with_identical_ticket_values(self):
        other = replace(DEMO, session=replace(DEMO.session, project_id="project_second"))
        order = dict(self.request, project=other.session.project_id)
        receipt = dict(self.ack, project=other.session.project_id)
        self.assertRaises(ValueError, self.relay, order, receipt)
        self.dispatch.assert_not_called()
        self.assertRaises(ValueError, self.relay, self.request, receipt)
        self.dispatch.assert_called_once_with(DEMO)
        dispatch = Mock(return_value=(Event(other, "finish", False), 0))
        exchange(other, self.preflight, MarkerPermissions([(other, self.preflight)]), Mock(),
                 iter([order, receipt]).__next__, self.output.append,
                 lambda grant: Bridge(grant, dispatch))
        dispatch.assert_called_once_with(other)
        self.assertNotIn("project_demo", self.output[-1])
