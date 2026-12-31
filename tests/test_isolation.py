import os
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from acc.isolation import Lab, demo, git


class IsolationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "lab"

    def test_demo(self):
        report = demo(self.root)
        self.assertEqual(report["blocked"], ["review required", "stale review", "path conflict"])
        self.assertEqual(report["preserved"], 3)
        self.assertEqual(len(set(report["branches"])), 3)
        repo = self.root / "fixture.git"
        self.assertEqual(git(repo, "remote"), "")
        self.assertEqual(git(repo, "ls-tree", "--name-only", "main"), "alpha.json\nbeta.json")
        for merge, check in zip(report["merges"], report["checked"]):
            self.assertEqual(git(repo, "show", "-s", "--format=%P", merge),
                             check["base"] + " " + check["head"])
            self.assertEqual(git(repo, "rev-parse", merge + "^{tree}"), check["tree"])
        self.assertIn('"slot": 3', (self.root / "slot-3/alpha.json").read_text())
        self.assertIn('"slot": 1', git(repo, "show", "main:alpha.json"))

    def test_scope_and_existing_root(self):
        for name in ("../a.json", "other/a.json", ".git", "/a.json", "A.json", "a.json\n"):
            with self.assertRaises(ValueError):
                Lab(self.root, (name,))
        lab = Lab(self.root, ("a.json", "b.json"))
        with self.assertRaises(FileExistsError):
            Lab(self.root, ("a.json",))
        for slot, path in [(True, "a.json"), (0, "a.json"), (1, "b.json"), (1, "../b.json")]:
            with self.assertRaises(ValueError):
                lab.submit(slot, path, 1)
        self.assertEqual(lab.main(), lab.seed)

    def test_preserve_dirty_and_symlink(self):
        lab = Lab(self.root, ("a.json", "b.json"))
        target = self.root / "slot-2/b.json"
        target.write_text("existing work")
        (self.root / "slot-1/a.json").symlink_to(target)
        for n in (1, 2):
            with self.assertRaisesRegex(ValueError, "dirty"):
                lab.submit(n, lab.scopes[n], 3)
        self.assertEqual(target.read_text(), "existing work")

    def test_reject_wrong_branch(self):
        lab = Lab(self.root, ("a.json",))
        git(lab.workspace(1), "switch", "-c", "different")
        with self.assertRaisesRegex(ValueError, "binding"):
            lab.submit(1, "a.json", 1)

    def test_reject_extra_committed_path(self):
        lab = Lab(self.root, ("a.json",))
        folder = lab.workspace(1)
        (folder / "other").write_text("outside")
        git(folder, "add", "other")
        git(folder, "commit", "-m", "out of scope")
        with self.assertRaisesRegex(ValueError, "outside"):
            lab.inspect(1)
        self.assertEqual(lab.main(), lab.seed)

    def test_failed_checks(self):
        lab = Lab(self.root, ("a.json",))
        head = lab.submit(1, "a.json", 0)
        with self.assertRaisesRegex(ValueError, "test failed"):
            lab.inspect(1)
        self.assertEqual(lab.main(), lab.seed)
        self.assertEqual(git(lab.workspace(1), "rev-parse", "HEAD"), head)

    def test_recheck_review_and_dirty_work(self):
        lab = Lab(self.root, ("a.json",))
        lab.submit(1, "a.json", 2)
        checked = lab.inspect(1)
        with self.assertRaisesRegex(ValueError, "review required"):
            lab.integrate(checked, approved=1)
        with self.assertRaisesRegex(ValueError, "stale review"):
            lab.integrate(replace(checked, head=lab.seed), approved=True)
        with self.assertRaisesRegex(ValueError, "already submitted"):
            lab.submit(1, "a.json", 3)
        note = lab.workspace(1) / "note"
        note.write_text("pending")
        with self.assertRaisesRegex(ValueError, "dirty"):
            lab.integrate(checked, approved=True)
        self.assertEqual(note.read_text(), "pending")
        self.assertEqual(lab.main(), lab.seed)

    def test_inherited_paths(self):
        path = str(self.root.parent / "unused")
        with patch.dict(os.environ, GIT_DIR=path, GIT_INDEX_FILE=path, GIT_WORK_TREE=path):
            lab = Lab(self.root, ("a.json",))
            lab.submit(1, "a.json", 1)
            lab.inspect(1)
        self.assertFalse(Path(path).exists())

    def test_branch_moves_during_integration(self):
        lab = Lab(self.root, ("a.json",))
        lab.submit(1, "a.json", 1)
        checked = lab.inspect(1)
        folder = lab.workspace(1)

        def advance_before_publish(repo, *args, **kwargs):
            if args == ("update-ref", "--stdin"):
                git(folder, "commit", "--allow-empty", "-m", "New work")
            return git(repo, *args, **kwargs)

        with patch("acc.isolation.git", side_effect=advance_before_publish):
            with self.assertRaises(subprocess.CalledProcessError):
                lab.integrate(checked, approved=True)
        self.assertEqual(lab.main(), lab.seed)
        self.assertEqual(git(folder, "rev-parse", "HEAD^"), checked.head)
