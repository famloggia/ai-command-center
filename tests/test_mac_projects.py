import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import mac_projects as view


class PersonalProjects(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Projects"
        self.root.mkdir()

    def test_only_direct_visible_folders_unchanged(self):
        (self.root / "Zeta" / "Nested").mkdir(parents=True)
        (self.root / "alfa è").mkdir()
        (self.root / ".private").mkdir()
        (self.root / "bad\nname").mkdir()
        (self.root / "bad\u202ename").mkdir()
        (self.root / "alias").symlink_to(self.root / "Zeta")
        (self.root / "file").write_text("private")
        def state():
            return {p: p.lstat().st_mtime_ns for p in [self.root, *self.root.rglob("*")]}
        before = state()
        self.assertEqual(view.folders(self.root), ["alfa è", "Zeta"])
        self.assertEqual(before, state())

    def test_missing_and_linked_root(self):
        other = self.root.parent / "other"
        with self.assertRaises(FileNotFoundError):
            view.folders(other)
        self.assertFalse(other.exists())
        other.symlink_to(self.root)
        with self.assertRaises(OSError):
            view.folders(other)

    def test_empty_and_foreign_owner(self):
        self.assertEqual(view.folders(self.root), [])
        with patch.object(os, "getuid", return_value=-1):
            with self.assertRaises(PermissionError):
                view.folders(self.root)

    def test_reject_arguments_before_read(self):
        with patch.object(view.sys, "argv", ["command", "--demo"]), patch.object(view, "folders") as read:
            self.assertEqual(view.main(), 2)
            read.assert_not_called()

    def test_private_pipe_and_sanitized_failure(self):
        names = ["Example è"]
        out = io.StringIO()
        with patch.object(view.sys, "platform", "darwin"), patch.object(view.sys, "argv", ["command"]), \
                patch.object(view, "folders", return_value=names), patch.object(subprocess, "run") as run, \
                redirect_stdout(out):
            self.assertEqual(view.main(), 0)
            self.assertEqual(json.loads(run.call_args.kwargs["input"]), names)
            self.assertNotIn(names[0], str(run.call_args.args))
            run.side_effect = OSError(names[0])
            self.assertEqual(view.main(), 1)
        self.assertNotIn(names[0], out.getvalue())
