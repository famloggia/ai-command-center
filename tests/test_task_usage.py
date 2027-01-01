"""Offline project routes. Never open a provider or the user's journal."""
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from acc.adapter import Event
from acc.automatic import run_project
from acc.collector import resume
from acc.journal import journal
from acc.usage import FIELDS, bind, record, summary, task_usage
from scripts.check_sessions import A, B

RUN = "run_fixture"


def answer(prompt):
    message, _ = json.JSONDecoder().raw_decode(prompt[prompt.index("{"):])
    if "phase" in message:
        del message["phase"], message["exitCode"]
        message["action"] = "acknowledged"
    return message


class TaskUsageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        stub = patch("acc.relay.execute", side_effect=lambda g, emit:
                     (Event(g, "finish", False), 0))
        self.dispatch = stub.start()
        self.addCleanup(stub.stop)
        self.messages = []

    def deliver(self, grant, thread, respond=answer, **usage):
        client = Mock(thread=thread, usage=usage)
        client.ask.side_effect = respond
        with journal(self.root) as db:
            run_project(client, Mock(), self.messages.append, db, grant, RUN)
        self.assertEqual(client.ask.call_count, 2)

    def test_two_projects_same_task_and_correlation_after_restart(self):
        self.deliver(A, "first", inputTokens=5, outputTokens=0)
        self.deliver(B, "second", inputTokens=9)
        with journal(self.root, readonly=True) as db:
            for grant, value, output in [(A, 5, 0), (B, 9, None)]:
                self.assertEqual(task_usage(db, grant, RUN),
                                 dict(zip(FIELDS, [value, output, None, None])))
                self.assertEqual(resume(db, grant.session)[-1]["detail"], "acknowledged")
                data = summary(db, grant.session.project_id)
                self.assertEqual(data["receipts"], 1)
                self.assertEqual(data["metrics"]["inputTokens"]["total"], value)
                self.assertIsNone(task_usage(db, grant, "run_other"))
        self.assertEqual(self.dispatch.call_count, 2)

    def test_two_tasks_one_channel(self):
        other = replace(A, task_id="task_other", correlation_id="corr_other")
        self.deliver(A, "first", outputTokens=1)
        self.deliver(other, "second", outputTokens=2)
        with journal(self.root, readonly=True) as db:
            self.assertEqual(task_usage(db, A, RUN)["outputTokens"], 1)
            self.assertEqual(task_usage(db, other, RUN)["outputTokens"], 2)
            self.assertEqual(summary(db, A.session.project_id)["receipts"], 2)
            for wrong in (replace(A, session=replace(A.session, session_id="session_wrong")),
                          replace(A, issue_id="issue_wrong"), replace(A, task_id="task_other"),
                          replace(A, correlation_id="corr_other")):
                self.assertIsNone(task_usage(db, wrong, RUN))

    def test_receipt_reuse_before_first_turn(self):
        self.deliver(A, "first")
        ask = Mock()
        self.assertRaises(PermissionError, self.deliver, B, "first", ask)
        ask.assert_not_called()
        self.dispatch.assert_called_once()

    def test_swapped_and_unscoped_writes_fail(self):
        self.deliver(A, "first")
        self.deliver(B, "second")
        with journal(self.root) as db:
            for args in (dict(grant=B, run_id=RUN), dict(grant=A, run_id="run_wrong"), {}):
                self.assertRaises(PermissionError, record, db, A.session, "first", {}, **args)
            self.assertFalse(record(db, A.session, "first", {}, grant=A, run_id=RUN))
            self.assertRaises(ValueError, record, db, A.session, "first", {"inputTokens": 1},
                              grant=A, run_id=RUN)

    def test_unconfirmed_attempt_and_changed_thread(self):
        client = Mock(thread="first", usage={})

        def change(prompt):
            client.thread = "second"
            return answer(prompt)

        client.ask.side_effect = change
        with journal(self.root) as db:
            self.assertRaises(PermissionError, run_project, client, Mock(), self.messages.append,
                              db, A, RUN)
            self.assertRaises(PermissionError, record, db, A.session, "first", {},
                              grant=A, run_id=RUN)
            self.assertIsNone(task_usage(db, A, RUN))
        self.dispatch.assert_not_called()

    def test_lost_ack_does_not_count_or_block_other_project(self):
        def lose(prompt):
            if "exitCode" in prompt:
                raise TimeoutError
            return answer(prompt)

        self.assertRaises(TimeoutError, self.deliver, A, "first", lose)
        self.deliver(B, "second")
        with journal(self.root, readonly=True) as db:
            self.assertEqual(db.pending(A.session.project_id)[1], "result")
            self.assertIsNone(task_usage(db, A, RUN))
            self.assertEqual(summary(db, A.session.project_id)["receipts"], 0)
            self.assertEqual(task_usage(db, B, RUN), dict.fromkeys(FIELDS))

    def test_other_session_ack_cannot_complete_binding(self):
        other = replace(A, session=replace(A.session, session_id="session_wrong"))
        with journal(self.root) as db:
            bind(db, A, RUN, "first")
            db.reserve(other)
            db.advance(other, "result")
            db.collector(other).emit("orchestrator", "acknowledged")
            db.advance(other, "confirmed")
            self.assertRaises(PermissionError, record, db, A.session, "first", {},
                              grant=A, run_id=RUN)
            self.assertIsNone(task_usage(db, A, RUN))
            self.assertEqual(summary(db, A.session.project_id)["receipts"], 0)

    def test_no_backfill_or_raw_identifiers(self):
        with journal(self.root) as db:
            record(db, A.session, "legacy", {})
            self.assertRaises(PermissionError, bind, db, A, RUN, "legacy")
            self.assertIsNone(task_usage(db, A, RUN))
        self.deliver(A, "private-thread")
        with journal(self.root, readonly=True) as db:
            stored = str(list(db.db.iterdump())) + str(self.messages)
            for value in (A.session.project_id, A.task_id, A.correlation_id, RUN, "private-thread"):
                self.assertNotIn(value, stored)
