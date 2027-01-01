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
from contextlib import nullcontext
from unittest.mock import Mock
from scripts.check_restart import interrupt, recover

def marker(grant, emit):
    emit("start", "marker")
    emit("stdout", "acc-ready")
    emit("end", 0)
    return Event(grant, "finish", False), 0

root = Path(sys.argv[2])
early = sys.argv[3].endswith('-early')
if sys.argv[3] in ('interrupt', 'interrupt-early'):
    wire = Mock(root="synthetic")
    wire.receive.side_effect = [
        dict(id=1, result={}),
        dict(method="command/exec/outputDelta", params=dict(
            processId="corr_new", stream="stdout", deltaBase64="YWNjLXJlYWR5Cg==")),
        dict(id=3, result={}), dict(id=2, result=dict(exitCode=137))]
    with patch('acc.relay.execute', side_effect=marker):
        with patch("scripts.check_restart.local_server", return_value=nullcontext(wire)):
            interrupt(root, lambda: None, lambda expected: expected, early=early)
else:
    print(recover(root, early=early))
"""


def probe(root, stage, code=PROBE):
    return subprocess.run([sys.executable, "-I", "-B", "-c", code, str(drill.ROOT),
                           str(root), stage], capture_output=True, timeout=15)


class RestartTests(unittest.TestCase):
    def interrupted(self, early=False):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        first = probe(root, "interrupt-early" if early else "interrupt")
        self.assertEqual(first.returncode, drill.EARLY_EXIT if early else drill.INTERRUPTED, first.stderr)
        if early:
            self.assertEqual(first.stdout[65:], drill.STOP_PROOF)
        return root, first.stdout[:65]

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

    def test_before_result_two_processes(self):
        with patch.object(drill, "launch", side_effect=probe) as launch:
            report = drill.run(early=True)
        self.assertEqual([c.args[1] for c in launch.call_args_list],
                         ["interrupt-early", "recover-early"])
        self.assertEqual(report["interrupted"], "dispatching-review-required")
        self.assertEqual(report["recovered_outcome"], "unknown")
        self.assertFalse(report["terminal_recorded"])
        self.assertFalse(report["accepted"])
        self.assertEqual(report["automatic_retries"], 0)

    def test_cross_phase_rejected(self):
        for early in (False, True):
            root, _ = self.interrupted(early)
            with self.assertRaises(RuntimeError):
                drill.recover(root, early=not early)

    def test_dispatching_read_only_and_no_terminal(self):
        root, expected = self.interrupted(True)
        for _ in range(2):
            self.assertEqual(drill.recover(root, early=True).encode() + b"\n", expected)
        with journal(root, readonly=True) as history:
            self.assertEqual(history.pending(drill.A.session.project_id), (3, "dispatching"))
            self.assertEqual([r["kind"] for r in drill.resume(history, drill.A.session)[6:]],
                             ["orchestrator", "start", "stdout"])

    def test_dispatching_reject_spurious_end(self):
        root, _ = self.interrupted(True)
        with journal(root) as history, history.db:
            history.db.execute("UPDATE marker_events_v1 SET kind='end', detail='0' WHERE id=15")
        with self.assertRaises(RuntimeError):
            drill.recover(root, early=True)

    def test_dispatching_reject_position_gap(self):
        root, _ = self.interrupted(True)
        with journal(root) as history, history.db:
            history.db.execute("UPDATE marker_events_v1 SET position=4 WHERE id=15")
        with self.assertRaises(RuntimeError):
            drill.recover(root, early=True)

    def test_late_exit_cannot_validate_early_interruption(self):
        with patch.object(drill, "launch") as launch:
            launch.return_value.returncode = drill.INTERRUPTED
            launch.return_value.stdout = b"a"*64 + b"\n"
            with self.assertRaises(RuntimeError):
                drill.run(early=True)
            launch.assert_called_once()

    def test_early_requires_interactive_terminal(self):
        result = subprocess.run([sys.executable, "-m", "scripts.check_restart", "--before-result"],
                                input="", capture_output=True, text=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("interactive terminal", result.stderr)

    def test_exit_code_alone_is_insufficient(self):
        with patch.object(drill, "launch") as launch:
            launch.return_value.returncode = drill.EARLY_EXIT
            launch.return_value.stdout = b"a"*64 + b"\n"
            with self.assertRaises(RuntimeError):
                drill.run(early=True)
            launch.assert_called_once()

    def test_no_proof_for_normal_completion_or_missing_stop_ack(self):
        for code in (PROBE.replace("exitCode=137", "exitCode=0"),
                     PROBE.replace("dict(id=3, result={}), ", "")):
            with tempfile.TemporaryDirectory() as root:
                result = probe(root, "interrupt-early", code)
                self.assertNotEqual(result.returncode, drill.EARLY_EXIT)
                self.assertEqual(len(result.stdout), 65)
                self.assertNotIn(drill.STOP_PROOF, result.stdout)
