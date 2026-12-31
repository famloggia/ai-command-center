import subprocess
import sys
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from acc.current_session import ORIGIN, check, exclusive, project_directory, project_lock, validate


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path.cwd().resolve()
        self.thread = dict(id="fixture", modelProvider="openai", turns=[], cwd=str(self.root))
        self.usage = dict(ordinaryUsageAllowed=True, rateLimits=dict(
            planType="plus", spendControlReached=False, credits=dict(hasCredits=False, unlimited=False)))

    def verify(self, auth="chatgpt"):
        validate(dict(account=dict(type=auth)), self.usage, self.thread, "fixture", self.root)

    def test_exact_binding(self):
        self.verify()
        self.assertRaises(RuntimeError, self.verify, "apiKey")
        for field, value in [("id", "other"), ("cwd", str(self.root.parent)),
                             ("turns", [1]), ("modelProvider", "other")]:
            old = self.thread[field]
            self.thread[field] = value
            self.assertRaises(RuntimeError, self.verify)
            self.thread[field] = old

    def test_unknown_or_paid(self):
        for value in (None, False, 1):
            self.usage["ordinaryUsageAllowed"] = value
            self.assertRaises(RuntimeError, self.verify)
        self.usage["ordinaryUsageAllowed"] = True
        self.usage["rateLimits"]["credits"]["hasCredits"] = True
        self.assertRaises(RuntimeError, self.verify)

    def test_same_root_busy_until_release(self):
        with tempfile.TemporaryDirectory() as directory:
            with exclusive(directory):
                with self.assertRaises(BlockingIOError), exclusive(directory):
                    self.fail("duplicate binding")
            with exclusive(directory):
                pass


class WorktreeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "repo"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("remote", "add", "origin", ORIGIN)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True, timeout=10)

    def test_second_process_in_linked_worktree(self):
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                 "commit", "-q", "--allow-empty", "-m", "fixture")
        other = self.root.parent / "linked"
        self.git("worktree", "add", "-q", "--detach", str(other))
        probe = """
import sys
from acc.current_session import exclusive, project_directory
try:
    with exclusive(project_directory(sys.argv[1])):
        pass
except BlockingIOError:
    sys.exit(23)
"""
        def attempt():
            return subprocess.run([sys.executable, "-c", probe, str(other)], timeout=10).returncode

        with exclusive(project_directory(self.root)):
            self.assertEqual(attempt(), 23)
        self.assertEqual(attempt(), 0)

    def test_wrong_and_multiple_origins(self):
        self.git("remote", "set-url", "origin", "wrong")
        self.assertRaises(RuntimeError, project_directory, self.root)
        self.git("remote", "set-url", "origin", ORIGIN)
        self.git("remote", "set-url", "--add", "origin", "other")
        self.assertRaises(RuntimeError, project_directory, self.root)

    def test_nested_or_redirected_checkout(self):
        nested = self.root / "nested"
        nested.mkdir()
        self.assertRaises(RuntimeError, project_directory, nested)
        with patch.dict("os.environ", GIT_COMMON_DIR=str(nested)):
            self.assertRaises(RuntimeError, project_directory, self.root)

    def test_changed_thread_stops_before_server(self):
        with patch.dict("os.environ", CODEX_THREAD_ID="other"), patch("subprocess.Popen") as popen:
            self.assertRaises(RuntimeError, check, "fixture", self.root)
            popen.assert_not_called()

    def test_independent_clone_excluded_then_released(self):
        self.git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                 "commit", "-q", "--allow-empty", "-m", "fixture")
        other = self.root.parent / "other"
        self.git("clone", "--no-local", "-q", ".", str(other))
        self.git("-C", str(other), "remote", "set-url", "origin", ORIGIN)
        self.assertNotEqual(project_directory(self.root), project_directory(other))
        probe = """
from pathlib import Path
from acc.current_session import project_lock
import sys
root = Path(sys.argv[1])
try:
    with project_lock(root, root.parent):
        pass
except BlockingIOError:
    sys.exit(23)
"""
        def attempt():
            return subprocess.run([sys.executable, "-c", probe, str(other)], timeout=10).returncode

        with project_lock(self.root, self.root.parent):
            self.assertEqual(attempt(), 23)
        self.assertEqual(attempt(), 0)

    def test_refuse_shared_or_redirected_lock(self):
        home = self.root.parent
        with project_lock(self.root, home):
            pass
        target, = home.glob(".ai-command-center-lock-*")
        target.chmod(0o755)
        with self.assertRaises(RuntimeError), project_lock(self.root, home):
            self.fail()
        target.rmdir()
        target.symlink_to(self.root)
        with self.assertRaises(OSError), project_lock(self.root, home):
            self.fail()

    def test_distinct_synthetic_projects_do_not_contend(self):
        home = self.root.parent
        other = home / "second"
        self.git("init", "-q", str(other))
        remote = "https://example.invalid/synthetic/second.git"
        self.git("-C", str(other), "remote", "add", "origin", remote)
        with project_lock(self.root, home), patch("acc.current_session.ORIGIN", remote):
            with project_lock(other, home):
                self.assertEqual(len(list(home.glob(".ai-command-center-lock-*"))), 2)


    def test_abrupt_exit_releases_both_locks(self):
        import select
        import signal
        probe = """
from pathlib import Path
from acc.current_session import project_lock
import sys
root = Path(sys.argv[1])
with project_lock(root, root.parent):
    print("ready", flush=True)
    sys.stdin.read()
"""
        with subprocess.Popen([sys.executable, "-c", probe, str(self.root)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                self.assertTrue(select.select([child.stdout], [], [], 10)[0])
                self.assertEqual(child.stdout.readline(), b"ready\n")
                with self.assertRaises(BlockingIOError), project_lock(self.root, self.root.parent):
                    self.fail("concurrent lock holder")
                child.kill()
                self.assertEqual(child.wait(timeout=5), -signal.SIGKILL)
            finally:
                if child.poll() is None:
                    child.kill()
        with project_lock(self.root, self.root.parent) as common:
            self.assertEqual(common, self.root / ".git")
            target, = self.root.parent.glob(".ai-command-center-lock-*")
            self.assertEqual(list(target.iterdir()), [])


class SenderTests(unittest.TestCase):
    def test_account_binding_and_expiry(self):
        from acc.current_session import bound
        from contextlib import nullcontext
        owner = "owner@example.invalid"
        with patch("acc.current_session.project_lock", return_value=nullcontext("fixture")), \
                patch("acc.current_session.check", side_effect=[owner, "other@example.invalid"]):
            with bound() as verify:
                valid = dict(account=dict(type="chatgpt", email=owner))
                verify(valid)
                for data in (dict(type="apiKey", email=owner), dict(type="chatgpt"),
                             dict(type="chatgpt", email="other@example.invalid")):
                    with self.assertRaises(RuntimeError) as failure:
                        verify(dict(account=data))
                    self.assertNotIn("@", str(failure.exception))
                self.assertRaises(RuntimeError, verify)
            self.assertRaises(RuntimeError, verify, valid)
