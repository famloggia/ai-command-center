import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from acc.journal import journal
from scripts import check_restart as drill


# Only the fixed marker and session are substituted. Both interpreters are real.
PROBE = """
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
from acc.adapter import Event
from scripts.check_restart import interrupt, recover

def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0

root = Path(sys.argv[2])
if sys.argv[3] == 'interrupt':
    with patch('acc.relay.execute', side_effect=marker):
        interrupt(root, lambda: None, lambda expected: expected)
else:
    print(recover(root))
"""


def probe(root, stage):
    return subprocess.run([sys.executable, "-I", "-B", "-c", PROBE, str(drill.ROOT),
                           str(root), stage], capture_output=True, timeout=15)


class RestartTests(unittest.TestCase):
    def interrupted(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        first = probe(root, "interrupt")
        self.assertEqual(first.returncode, drill.INTERRUPTED, first.stderr)
        return root, first.stdout

    def test_two_interpreters(self):
        with patch.object(drill, "launch", side_effect=probe) as launch:
            report = drill.run()
        self.assertEqual([c.args[1] for c in launch.call_args_list], ["interrupt", "recover"])
        self.assertEqual(report["interrupted"], "result-review-required")
        self.assertFalse(report["accepted"])

    def test_read_only_recovery_is_repeatable(self):
        root, expected = self.interrupted()
        for _ in range(2):
            self.assertEqual(drill.recover(root).encode() + b"\n", expected)

    def test_false_confirmation(self):
        root, _ = self.interrupted()
        with journal(root) as history, history.db:
            history.db.execute("UPDATE markers SET phase='confirmed' WHERE seq=3")
        with self.assertRaises(RuntimeError):
            drill.recover(root)

    def test_incomplete_stream(self):
        root, _ = self.interrupted()
        with journal(root) as history, history.db:
            history.db.execute("DELETE FROM marker_events_v1 WHERE id=17")
        with self.assertRaises(RuntimeError):
            drill.recover(root)

    def test_swapped_task(self):
        root, _ = self.interrupted()
        with journal(root) as history, history.db:
            history.db.execute("UPDATE marker_events_v1 SET task=zeroblob(32) WHERE id=17")
        with self.assertRaises(RuntimeError):
            drill.recover(root)

    def test_changed_beacon_log(self):
        def changed(root, stage):
            if stage == "recover":
                with journal(root) as history, history.db:
                    history.db.execute("UPDATE marker_events_v1 SET detail='changed' WHERE id=12")
            return probe(root, stage)
        with patch.object(drill, "launch", side_effect=changed), self.assertRaises(RuntimeError):
            drill.run()

    def test_unexpected_exit_never_restarts(self):
        with patch.object(drill, "launch") as launch:
            launch.return_value.returncode = 1
            with self.assertRaises(RuntimeError):
                drill.run()
            launch.assert_called_once()

    def test_piped_approval_denied(self):
        result = subprocess.run([sys.executable, "-m", "scripts.check_restart"],
                                input="", capture_output=True, text=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("interactive terminal", result.stderr)
