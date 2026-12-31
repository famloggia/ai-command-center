import json
import tempfile
import unittest
from contextlib import ExitStack, nullcontext
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from acc.adapter import Event
from acc.automatic import main
from acc.bridge import DEMO
from acc.journal import journal
from acc.subscription import Endpoint
from acc.usage import record, summary

SESSION = DEMO.session
PROJECT = SESSION.project_id


def update(turn, **total):
    return dict(method="thread/tokenUsage/updated", params=dict(
        threadId="private-thread", turnId=turn, tokenUsage=dict(total=total)))


class UsageTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.history = stack.enter_context(journal(self.root))

    def test_issue_19_rebuild_and_replay(self):
        def batch(db):
            return [record(db, SESSION, key, values) for key, values in [
                ("A", dict(inputTokens=10, outputTokens=4)),
                ("A", dict(inputTokens=10, outputTokens=4)),
                ("B", dict(outputTokens=6))]]

        self.assertEqual(batch(self.history), [True, False, True])
        expected = summary(self.history, PROJECT, SESSION)
        self.assertEqual(expected["receipts"], 2)
        self.assertEqual(expected["metrics"]["inputTokens"],
                         dict(known=1, subtotal=10, total=None, status="incomplete"))
        self.assertEqual(expected["metrics"]["outputTokens"],
                         dict(known=2, subtotal=10, total=10, status="complete"))
        with journal(self.root) as db:
            self.assertEqual(summary(db, PROJECT), expected)
            self.assertEqual(batch(db), [False] * 3)
        with journal(self.root, readonly=True) as db:
            self.assertEqual(summary(db, PROJECT), expected)

    def test_scope_and_conflicting_replay(self):
        other = replace(SESSION, session_id="session_next")
        foreign = replace(SESSION, project_id="project_next")
        for i, session in enumerate((SESSION, other, foreign), 1):
            record(self.history, session, str(i), dict(outputTokens=i))
        for session in (SESSION, other, foreign):
            with self.assertRaises(ValueError):
                record(self.history, session, "1", dict(outputTokens=8))
        with self.assertRaises(ValueError):
            summary(self.history, PROJECT, foreign)
        self.assertEqual(summary(self.history, PROJECT)["metrics"]["outputTokens"]["total"], 3)
        self.assertEqual(summary(self.history, PROJECT, other)["receipts"], 1)

    def test_missing_and_measured_zero(self):
        empty = dict(status="unavailable", known=0, total=None, subtotal=None)
        self.assertEqual(summary(self.history, PROJECT)["metrics"]["inputTokens"], empty)
        record(self.history, SESSION, "a", dict(outputTokens=None, cachedInputTokens=0))
        data = summary(self.history, PROJECT)
        self.assertEqual(data["unit"], "tokens")
        self.assertEqual(data["source"], "codex.thread.total")
        self.assertEqual(data["metrics"]["outputTokens"], empty)
        self.assertEqual(data["metrics"]["cachedInputTokens"]["total"], 0)

    def test_invalid_values_and_large_aggregate(self):
        for value in (True, -1, 0.5, "12", 2**63):
            with self.assertRaises(ValueError):
                record(self.history, SESSION, "x", dict(inputTokens=value))
        for key in ("a", "b"):
            record(self.history, SESSION, key, dict(inputTokens=2**62))
        self.assertEqual(summary(self.history, PROJECT)["metrics"]["inputTokens"]["total"], 2**63)

    def test_private_values_excluded_before_sql(self):
        sql = []
        self.history.db.set_trace_callback(sql.append)
        record(self.history, SESSION, "private-thread", dict(prompt="private-text", inputTokens=1))
        for raw in ("private-thread", "private-text", PROJECT, SESSION.session_id):
            self.assertNotIn(raw, str(sql))

    def test_foreign_update_rejected(self):
        client = Endpoint(Mock(), Mock())
        client.thread = "private-thread"
        client._start = Mock(return_value="local")
        client.wire.receive.return_value = update("foreign", inputTokens=10)
        with self.assertRaises(RuntimeError):
            client.ask("test")
        self.assertTrue(client.failed)

    def automatic(self, final):
        wire = Mock()
        client = Endpoint(wire, Mock())
        client.thread = "private-thread"
        client.gate = Mock()
        events = []

        def send(message):
            seq = message["id"]
            turn = str(seq)
            prompt = message["params"]["input"][0]["text"]
            answer, _ = json.JSONDecoder().raw_decode(prompt[prompt.index("{"):])
            if seq == 2:
                del answer["phase"], answer["exitCode"]
                answer["action"] = "acknowledged"
            if seq == 1 or final:
                events.append(update(turn, inputTokens=3))
            events.append(dict(id=seq, result=dict(turn=dict(id=turn))))
            if seq == 2 and final:
                events.extend([update(turn, **final)] * 2)
            events.append(dict(method="item/completed", params=dict(
                threadId=client.thread, turnId=turn,
                item=dict(type="agentMessage", text=json.dumps(answer)))))
            events.append(dict(method="turn/completed", params=dict(
                threadId=client.thread, turn=dict(id=turn, status="completed"))))

        wire.send.side_effect = send
        wire.receive.side_effect = lambda _: events.pop(0)
        with ExitStack() as stack:
            for name, value in (("journal", self.history), ("endpoint", client), ("bound", Mock())):
                stack.enter_context(patch("acc.automatic." + name, return_value=nullcontext(value)))
            stack.enter_context(patch("sys.argv", ["relay", "--demo"]))
            stack.enter_context(patch("builtins.print"))
            stack.enter_context(patch("acc.relay.execute", side_effect=lambda grant, emit:
                                      (Event(grant, "finish", False), 0)))
            main()
        self.assertEqual(wire.send.call_count, 2)
        with journal(self.root, readonly=True) as db:
            return summary(db, PROJECT)

    def test_automatic_final_cumulative_only(self):
        final = dict(inputTokens=10, outputTokens=4, cachedInputTokens=3, cacheWriteInputTokens=1)
        data = self.automatic(final)
        self.assertEqual(data["receipts"], 1)
        self.assertEqual({k: v["total"] for k, v in data["metrics"].items()}, final)

    def test_no_final_update_does_not_reuse_previous_turn(self):
        data = self.automatic(None)
        self.assertEqual(data["receipts"], 1)
        self.assertTrue(all(v["status"] == "unavailable" for v in data["metrics"].values()))
