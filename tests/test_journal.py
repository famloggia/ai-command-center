import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from acc.bridge import DEMO
from acc.journal import journal
from scripts.review_marker import review


class JournalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.project = DEMO.session.project_id
        self.fresh = replace(DEMO, task_id="task_new", correlation_id="corr_new")

    def test_process_exit_before_and_after_result(self):
        probe = """
from pathlib import Path
import os, sys
from acc.bridge import DEMO
from acc.journal import journal
with journal(Path(sys.argv[1])) as history:
    history.reserve(DEMO)
    if sys.argv[2] == "result":
        history.advance(DEMO, "result")
    os._exit(23)
"""
        for phase in ("dispatching", "result"):
            home = self.home / phase
            home.mkdir()
            child = subprocess.run([sys.executable, "-c", probe, str(home), phase], timeout=10)
            self.assertEqual(child.returncode, 23)
            with journal(home) as history:
                self.assertEqual(history.pending(self.project), (1, phase))
                self.assertRaises(PermissionError, history.reserve, self.fresh)
                self.assertRaises(PermissionError, history.reserve, DEMO)

    def test_review_is_scoped_and_never_restores_ticket(self):
        with journal(self.home) as history, patch("builtins.print") as output:
            history.reserve(DEMO)
            history.advance(DEMO, "result")
            review(history, ["status"], Mock())
            output.assert_called_once_with("REVIEW", 1, "result")
            for args in [("other", 1, "result"), (self.project, 2, "result"),
                         (self.project, 1, "dispatching")]:
                self.assertRaises(PermissionError, history.retire, *args)
            action = ["retire-reviewed", "1", "result"]
            self.assertRaises(RuntimeError, review, history, action, Mock(side_effect=RuntimeError))
            review(history, action, Mock())
            self.assertRaises(PermissionError, review, history, action, Mock())
        with journal(self.home) as history:
            self.assertRaises(PermissionError, history.reserve, DEMO)
            history.reserve(self.fresh)

    def test_confirmed_ticket_and_partial_reuse(self):
        with journal(self.home) as history:
            history.reserve(DEMO)
            self.assertRaises(PermissionError, history.advance, DEMO, "confirmed")
            history.advance(DEMO, "result")
            history.advance(DEMO, "confirmed")
        with journal(self.home) as history:
            self.assertIsNone(history.pending(self.project))
            for grant in (DEMO, replace(DEMO, task_id="task_new"),
                          replace(DEMO, correlation_id="corr_new")):
                self.assertRaises(PermissionError, history.reserve, grant)
            history.reserve(self.fresh)
            history.reserve(replace(DEMO, session=replace(DEMO.session, project_id="project_other")))

    def test_private_minimal_storage(self):
        with journal(self.home) as history:
            history.reserve(DEMO)
        path, = self.home.glob("*/markers.sqlite")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        for value in (DEMO.task_id, DEMO.correlation_id, self.project):
            self.assertNotIn(value.encode(), path.read_bytes())

    def test_unsafe_missing_or_corrupt_file_stops(self):
        with journal(self.home):
            pass
        path, = self.home.glob("*/markers.sqlite")
        path.chmod(0o644)
        with self.assertRaises(PermissionError), journal(self.home):
            self.fail()
        path.chmod(0o600)
        path.write_bytes(b"broken")
        with self.assertRaises(RuntimeError), journal(self.home):
            self.fail()
        path.unlink()
        with self.assertRaises(FileNotFoundError), journal(self.home):
            self.fail()
        path.symlink_to(self.home)
        with self.assertRaises(PermissionError), journal(self.home):
            self.fail()
