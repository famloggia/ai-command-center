import tempfile
import unittest
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from acc.bridge import DEMO
from acc.collector import resume
from acc.journal import journal
from acc.permissions import MarkerPermissions
from acc.relay import exchange


class CollectorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.session = DEMO.session

    def test_disconnect_resume_replay_and_gap(self):
        with journal(self.home) as history:
            self.assertEqual(resume(history, self.session), [])
            stream = history.collector(DEMO)
            stream.emit("start", "marker")
            stream.emit("stdout", "acc-ready")
            first = resume(history, self.session, limit=1)[0]
        with journal(self.home) as history:
            stream = history.collector(DEMO)
            self.assertFalse(stream.append(1, "start", "marker"))
            self.assertRaises(ValueError, stream.append, 2, "stderr", "other")
            self.assertRaises(ValueError, stream.append, 4, "end", 0)
            self.assertTrue(stream.append(3, "end", 0))
            rows = resume(history, self.session, first["cursor"])
            self.assertEqual([r["position"] for r in rows], [2, 3])
            self.assertEqual(first, resume(history, self.session)[0])
            self.assertEqual(rows[1]["task_id"], first["task_id"])
            self.assertNotEqual(first["task_id"], DEMO.task_id)
            self.assertEqual(datetime.fromisoformat(first["timestamp"]).tzinfo, timezone.utc)
            self.assertEqual(len(stream.after(1)), 2)
            self.assertRaises(ValueError, stream.after, 4)

    def test_scope_and_cursor_validation(self):
        with journal(self.home) as history:
            history.collector(DEMO).emit("start", "marker")
            for session in (replace(self.session, session_id="session_other"),
                            replace(self.session, agent_id="agent_other")):
                self.assertEqual(resume(history, session), [])
                self.assertRaises(PermissionError, history.collector(replace(DEMO, session=session)).after)
            other = replace(self.session, project_id="project_other")
            history.collector(replace(DEMO, session=other)).emit("error", "timeout")
            self.assertEqual(len(resume(history, self.session)), 1)
            self.assertEqual(resume(history, other)[0]["detail"], "timeout")
            for cursor, limit in ((True, 1), (-1, 1), (0, 501)):
                self.assertRaises(ValueError, resume, history, self.session, cursor, limit)

    def test_minimize_before_sql(self):
        value = "sensitive-fixture-987654"
        statements = []
        with journal(self.home) as history:
            history.db.set_trace_callback(statements.append)
            stream = history.collector(DEMO)
            for kind in ("stdout", "stderr", "error", "orchestrator", "developer"):
                stream.emit(kind, value)
            self.assertRaises(ValueError, stream.emit, value, value)
            self.assertRaises(ValueError, stream.emit, "end", False)
            self.assertTrue(all(r["detail"] == "[redacted]" for r in resume(history, self.session)))
        self.assertNotIn(value, str(statements))
        data = next(self.home.glob("*/markers.sqlite")).read_bytes()
        for item in (value, self.session.session_id, DEMO.task_id, DEMO.correlation_id):
            self.assertNotIn(item.encode(), data)

    def test_marker_wire_and_messages(self):
        wire = Mock(root="fixture")
        wire.receive.side_effect = [
            dict(id=1, result={}),
            dict(method="command/exec/outputDelta", params=dict(
                processId=DEMO.correlation_id, stream="stdout", deltaBase64="YWNjLXJlYWR5Cg==")),
            dict(method="command/exec/outputDelta", params=dict(
                processId=DEMO.correlation_id, stream="stderr", deltaBase64="cHJpdmF0ZQ==")),
            dict(id=2, result=dict(exitCode=0))]
        scope = dict(project=self.session.project_id, task=DEMO.task_id, correlation=DEMO.correlation_id)
        answers = iter([dict(scope, action="run_marker"), dict(scope, action="acknowledged")])
        check = Mock()
        with journal(self.home) as history, patch("acc.bridge.local_server", return_value=nullcontext(wire)):
            exchange(DEMO, check, MarkerPermissions([(DEMO, check)]), history, answers.__next__, Mock())
            self.assertEqual([(r["kind"], r["detail"]) for r in resume(history, self.session)],
                             [("orchestrator", "run_marker"), ("start", "marker"),
                              ("stdout", "acc-ready"), ("stderr", "[redacted]"), ("end", "0"),
                              ("developer", "marker_finished"), ("orchestrator", "acknowledged")])

    def test_lost_connection_records_only_category(self):
        check = Mock()
        with journal(self.home) as history:
            with self.assertRaises(BrokenPipeError):
                exchange(DEMO, check, MarkerPermissions([(DEMO, check)]), history,
                         Mock(side_effect=BrokenPipeError("sensitive")), Mock())
            self.assertEqual(history.collector(DEMO).after()[0][2:], ("error", "disconnected"))

    def test_resume_rejects_missing_and_foreign_cursor(self):
        with journal(self.home) as history:
            self.assertRaises(ValueError, resume, history, self.session, 1)
            history.collector(DEMO).emit("start", "marker")
            cursor = resume(history, self.session)[0]["cursor"]
            other = replace(self.session, project_id="project_other")
            self.assertRaises(ValueError, resume, history, other, cursor)
            self.assertRaises(ValueError, resume, history, self.session, cursor + 1)
            self.assertEqual(resume(history, self.session, cursor), [])
