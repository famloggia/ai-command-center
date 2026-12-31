import json
import unittest
from dataclasses import replace
from pathlib import Path

from acc.adapter import Adapter, Attempt, Event, MockAdapter, Operation, Session, State, UnsupportedOperation
from contracts.v1 import read_export


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.session = Session("project_a", "agent_a", "session_a")
        self.request = Attempt(self.session, "issue_a", "task_a", "corr_a")
        self.client: Adapter = MockAdapter()

    def test_deterministic_success_and_failure(self):
        for fail in (False, True):
            for _ in range(2):
                client = MockAdapter(fail=fail)
                self.assertEqual(client.state, State.NEW)
                client.open(self.session)
                self.assertEqual(client.state, State.READY)
                self.assertEqual(client.start(Operation.SIMULATE, self.request),
                                 Event(self.request, "start", True))
                self.assertEqual(client.state, State.RUNNING)
                self.assertEqual(client.poll(self.request),
                                 Event(self.request, "fail" if fail else "finish", True))
                self.assertEqual(client.state, State.READY)
                client.close()
                self.assertEqual(client.state, State.CLOSED)

    def test_unsupported_is_not_success(self):
        c = self.client
        c.open(self.session)
        self.assertEqual(c.capabilities, {Operation.SIMULATE})
        for operation in (Operation.EXECUTE, Operation.HANDOFF, Operation.CANCEL, "simulate"):
            with self.assertRaises(UnsupportedOperation):
                c.start(operation, self.request)
            self.assertEqual(c.state, State.READY)
        c.start(Operation.SIMULATE, self.request)
        with self.assertRaises(UnsupportedOperation):
            c.cancel(self.request)
        self.assertEqual(c.state, State.RUNNING)
        self.assertEqual(c.poll(self.request).phase, "finish")

    def test_transition_guards(self):
        c = self.client
        start = lambda: c.start(Operation.SIMULATE, self.request)
        poll = lambda: c.poll(self.request)
        for action in (start, poll, c.close):
            self.assertRaises(RuntimeError, action)
        c.open(self.session)
        start()
        for action in (start, c.close):
            self.assertRaises(RuntimeError, action)
        poll()
        self.assertRaises(RuntimeError, poll)
        c.close()
        self.assertRaises(RuntimeError, c.open, self.session)
        self.assertRaises(RuntimeError, start)

    def test_scope_and_correlation(self):
        c = self.client
        c.open(self.session)
        for key, value in (("project_id", "project_b"), ("agent_id", "agent_b"),
                           ("session_id", "session_b")):
            other = replace(self.request, session=replace(self.session, **{key: value}))
            self.assertRaises(ValueError, c.start, Operation.SIMULATE, other)
        c.start(Operation.SIMULATE, self.request)
        retry = replace(self.request, correlation_id="corr_b")
        self.assertRaises(ValueError, c.poll, retry)
        self.assertEqual(c.poll(self.request).attempt, self.request)
        self.assertRaises(ValueError, c.start, Operation.SIMULATE, self.request)
        self.assertRaises(ValueError, c.start, Operation.SIMULATE, replace(retry, issue_id="issue_b"))
        self.assertEqual(c.start(Operation.SIMULATE, retry).attempt, retry)

    def test_reject_invalid_identity(self):
        self.assertRaises(ValueError, replace, self.request, task_id=None)
        self.assertRaises(ValueError, replace, self.session, agent_id="project_a")
        self.assertRaises(ValueError, replace, self.request, correlation_id="corr_../")
        self.assertRaises(ValueError, self.client.open, None)
        self.assertEqual(self.client.state, State.NEW)

    def test_v1_projection_on_synthetic_records(self):
        lines = (Path(__file__).parent / "fixtures/synthetic.jsonl").read_text().splitlines()[:4]
        c = self.client
        c.open(self.session)
        events = [c.start(Operation.SIMULATE, self.request), c.poll(self.request)]
        for index, event in enumerate(events, 1):
            attempt = event.attempt
            lines.append(json.dumps(dict(
                kind="event", version=1, id=f"event_test{index}",
                timestamp=f"2026-01-01T00:00:0{index}Z", phase=event.phase,
                project_id=attempt.session.project_id, session_id=attempt.session.session_id,
                task_id=attempt.task_id, issue_id=attempt.issue_id,
                correlation_id=attempt.correlation_id)))
        records, gaps = read_export(lines)
        self.assertEqual(len(records), 6)
        self.assertFalse(gaps)
