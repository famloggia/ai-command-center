import json
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from acc.adapter import Attempt, Event, MockAdapter, Operation, Session, State
from acc.provider_sdk import DeferredExample, Provider, demo, exercise, negotiate
from acc.team import from_dict

FIXTURE = Path(__file__).parent / "fixtures" / "provider_sdk.json"
BASIC = frozenset({Operation.SIMULATE})
BOTH = BASIC | {Operation.CANCEL}
DEV = frozenset({"developer"})


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE.read_bytes())
        self.team = from_dict(self.data["team"])
        self.job = Attempt(Session("project_demo", "agent_dev", "session_demo"),
                           "issue_demo", "task_demo", "corr_demo")
        self.factory = Mock(side_effect=MockAdapter)
        self.provider = Provider(1, DEV, BASIC, self.factory)

    def test_portable_without_external_access(self):
        raw = FIXTURE.read_bytes()
        denied = AssertionError("external dependency")
        env = Mock()
        env.get.side_effect = denied
        with patch("builtins.open", side_effect=denied), patch("io.open", side_effect=denied), \
                patch("socket.socket", side_effect=denied), patch("subprocess.Popen", side_effect=denied), \
                patch("os.environ", new=env), patch("getpass.getpass", side_effect=denied):
            rows = demo(raw)
            self.assertEqual(rows, demo(raw))
        self.assertFalse(env.mock_calls)
        self.assertEqual([r["outcome"] for r in rows], ["finish", "finish", "unsupported", "cancelled"])
        self.assertEqual([r["polls"] for r in rows], [1, 2, 0, 0])
        self.assertTrue(all(r["activation_authorized"] is False for r in rows))
        self.assertEqual(rows[0]["omitted"], ["cancel"])
        self.assertEqual(rows[2]["missing"], ["cancel"])
        self.assertEqual(rows[2]["enabled"], [])
        for private in ("agent_dev", "project_demo", "session_", "corr_", "issue_", "task_"):
            self.assertNotIn(private, json.dumps(rows))

    def test_missing_required_never_constructs(self):
        report = exercise(self.provider, self.team, self.job, BOTH, cancel=True)
        self.assertEqual(report["outcome"], "unsupported")
        self.factory.assert_not_called()

    def test_explicit_cancellation_only(self):
        with self.assertRaises(ValueError):
            exercise(self.provider, self.team, self.job, BASIC, BOTH - BASIC, cancel=True)
        self.factory.assert_not_called()

    def test_no_unrequested_capabilities(self):
        provider = Provider(1, DEV, BOTH, DeferredExample)
        self.assertEqual(negotiate(provider, BASIC).enabled, BASIC)

    def test_malformed_descriptors(self):
        for change in (dict(version=True), dict(version=2), dict(roles=frozenset({"other"})),
                       dict(capabilities=set(BASIC)), dict(capabilities=BASIC | {Operation.EXECUTE}),
                       dict(factory=None), dict(roles=frozenset())):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replace(self.provider, **change)

    def test_no_live_or_ambiguous_request(self):
        for required, optional in ((BASIC, BASIC), (BASIC, {Operation.CANCEL}), (frozenset(), BASIC),
                                   (BASIC | {Operation.EXECUTE}, frozenset()),
                                   (BASIC, frozenset({Operation.HANDOFF}))):
            with self.assertRaises(ValueError):
                exercise(self.provider, self.team, self.job, required, optional)
        self.factory.assert_not_called()

    def test_session_binding(self):
        for change in (dict(project_id="project_other"), dict(agent_id="agent_other"),
                       dict(agent_id="agent_lead")):
            job = replace(self.job, session=replace(self.job.session, **change))
            with self.assertRaises(ValueError):
                exercise(self.provider, self.team, job)
        self.factory.assert_not_called()

    def test_no_delegation(self):
        lead, dev = self.team.members
        team = replace(self.team, members=(lead, replace(dev, subagent=True)))
        with self.assertRaises(ValueError):
            exercise(self.provider, team, self.job)
        self.factory.assert_not_called()

    def test_injected_factory_and_failure_cleanup(self):
        client = MockAdapter(fail=True)
        provider = replace(self.provider, factory=lambda: client)
        result = exercise(provider, self.team, self.job)
        self.assertEqual(result["outcome"], "fail")
        self.assertIs(client.state, State.CLOSED)
        with self.assertRaises(ValueError):
            exercise(provider, self.team, self.job)

    def test_incorrect_declaration_stops_before_open(self):
        client = DeferredExample()
        with self.assertRaises(ValueError):
            exercise(replace(self.provider, factory=lambda: client), self.team, self.job)
        self.assertIs(client.state, State.NEW)

    def test_capability_change_after_open(self):
        class Changed(MockAdapter):
            @property
            def capabilities(self):
                return BASIC if self.state is State.NEW else BOTH

        client = Changed()
        with self.assertRaises(ValueError):
            exercise(replace(self.provider, factory=lambda: client), self.team, self.job)
        self.assertIs(client.state, State.CLOSED)

    def test_wrong_start_stops_before_poll(self):
        class Broken(MockAdapter):
            def start(self, operation, attempt):
                super().start(operation, attempt)
                return Event(attempt, "start", False)

        client = Broken()
        client.poll = Mock()
        with self.assertRaises(ValueError):
            exercise(replace(self.provider, factory=lambda: client), self.team, self.job)
        client.poll.assert_not_called()

    def test_unconfirmed_close(self):
        client = MockAdapter()
        client.close = Mock()
        with self.assertRaises(ValueError):
            exercise(replace(self.provider, factory=lambda: client), self.team, self.job)
        client.close.assert_called_once()

    def test_wrong_terminal_never_passes(self):
        class Broken(MockAdapter):
            def poll(self, attempt):
                super().poll(attempt)
                return reply

        for reply in (Event(self.job, "finish", False), Event(self.job, "finish", 1),
                      Event(self.job, "other", True), Event(replace(self.job, task_id="task_other"), "finish", True)):
            client = Broken()
            with self.assertRaises(ValueError):
                exercise(replace(self.provider, factory=lambda: client), self.team, self.job)
            self.assertIs(client.state, State.CLOSED)

    def test_no_unconfirmed_cancellation(self):
        class Broken(DeferredExample):
            def cancel(self, attempt):
                super().cancel(attempt)
                return Event(attempt, "finish", True)

        with self.assertRaises(ValueError):
            exercise(Provider(1, DEV, BOTH, Broken), self.team, self.job, BOTH, cancel=True)

    def test_bounded_poll(self):
        client = MockAdapter()
        client.poll = Mock(return_value=None)
        with self.assertRaises(ValueError):
            exercise(replace(self.provider, factory=lambda: client), self.team, self.job)
        self.assertEqual(client.poll.call_count, 2)
        self.assertIs(client.state, State.RUNNING)

    def test_example_does_not_consume_wrong_attempt(self):
        client = DeferredExample()
        client.open(self.job.session)
        client.start(Operation.SIMULATE, self.job)
        with self.assertRaises(ValueError):
            client.poll(replace(self.job, issue_id="issue_other"))
        self.assertIsNone(client.poll(self.job))
        self.assertEqual(client.poll(self.job), Event(self.job, "finish", True))
        client.close()

    def test_strict_cli_schema(self):
        for change in (dict(provider="private.module"), dict(required=["simulate", "simulate"]),
                       dict(optional=["unknown"]), dict(path="private"), dict(cancel=1)):
            case = dict(self.data["cases"][0], **change)
            with self.assertRaises(ValueError):
                demo(json.dumps(dict(self.data, cases=[case])))
        for change in (dict(slot=True), dict(slot=0), dict(cases=[]), dict(cases=self.data["cases"] * 5)):
            with self.assertRaises(ValueError):
                demo(json.dumps(dict(self.data, **change)))
        with self.assertRaises(ValueError):
            demo('{"slot":1,"slot":2}')

    def test_cli_errors_are_generic(self):
        for raw in (b"private-canary", b"x" * 65537):
            proc = subprocess.run([sys.executable, "-m", "acc.provider_sdk"], input=raw,
                                  capture_output=True, timeout=5)
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, b"")
            self.assertTrue(proc.stderr.startswith(b"STOP"))
            self.assertNotIn(raw, proc.stderr)
