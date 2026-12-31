import base64
import unittest
from dataclasses import replace

from acc.adapter import Attempt, Operation, Session, State, UnsupportedOperation
from acc.codex_probe import CodexProbe, ProbeError


class Wire:
    root = "synthetic"

    def __init__(self):
        self.sent = []
        self.messages = [dict(id=1, result={})]

    def send(self, message):
        self.sent.append(message)

    def receive(self, deadline):
        if not self.messages:
            raise ProbeError("disconnected")
        return self.messages.pop(0)


def marker(key="corr_demo"):
    return dict(method="command/exec/outputDelta", params=dict(
        processId=key, stream="stdout", deltaBase64=base64.b64encode(b"acc-ready\n").decode()))


class CodexTests(unittest.TestCase):
    def setUp(self):
        self.wire = Wire()
        session = Session("project_demo", "agent_demo", "session_demo")
        self.grant = Attempt(session, "issue_demo", "task_demo", "corr_demo")
        self.client = CodexProbe(self.wire, self.grant)
        self.client.open(session)

    def test_fixed_command_and_exit(self):
        self.wire.messages.extend([marker(), dict(id=2, result=dict(exitCode=0))])
        event = self.client.start(Operation.EXECUTE, self.grant)
        self.assertFalse(event.simulated)
        sent = self.wire.sent
        self.assertEqual([m["method"] for m in sent], ["initialize", "initialized", "command/exec"])
        self.assertEqual(sent[-1]["params"]["sandboxPolicy"], dict(type="readOnly", networkAccess=False))
        self.assertEqual(self.client.poll(self.grant).phase, "finish")
        self.assertEqual(self.client.exit_code, 0)
        self.assertRaises(ProbeError, self.client.start, Operation.EXECUTE, self.grant)

    def test_no_delegation_or_scope_change(self):
        self.assertRaises(UnsupportedOperation, self.client.start, Operation.HANDOFF, self.grant)
        other = replace(self.grant, task_id="task_other")
        self.assertRaises(ProbeError, self.client.start, Operation.EXECUTE, other)
        self.assertEqual(len(self.wire.sent), 2)

    def test_wrong_marker(self):
        self.wire.messages.append(marker("corr_other"))
        self.assertRaises(ProbeError, self.client.start, Operation.EXECUTE, self.grant)
        self.assertIsNone(self.client.exit_code)

    def test_disconnect_after_ack_is_not_cancellation(self):
        self.wire.messages.extend([marker(), dict(id=3, result={})])
        self.client.start(Operation.EXECUTE, self.grant)
        self.assertRaises(ProbeError, self.client.cancel, self.grant)
        self.assertEqual(self.client.state, State.RUNNING)
        self.assertIsNone(self.client.exit_code)

    def test_termination_response_order(self):
        self.wire.messages.extend([marker(), dict(id=2, result=dict(exitCode=137)),
                                   dict(id=3, result={})])
        self.client.start(Operation.EXECUTE, self.grant)
        self.assertEqual(self.client.cancel(self.grant).phase, "fail")
        self.assertEqual(self.client.exit_code, 137)
        self.assertEqual(self.wire.sent[-1]["method"], "command/exec/terminate")
