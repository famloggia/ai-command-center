import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from acc.registry import Registry


class RegistryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.workspace = self.root / "sample"
        self.workspace.mkdir()
        self.store = self.root / "private"
        self.registry = Registry(self.store)
        self.key = "project_alpha"
        self.data = dict(name="Alpha", owners=["team"], workspace=str(self.workspace),
                         repository="demo/alpha", settings={"color": "#0088ff"})

    def create(self):
        self.registry.change("create", self.key, self.data)

    def test_edit_persists_after_reopen(self):
        self.create()
        other = self.root / "other"
        other.mkdir()
        patch = dict(name="Beta", owners=["one", "two"], workspace=str(other),
                     repository="demo/beta", settings={"description": "Sample"})
        self.registry.change("edit", self.key, patch)
        self.assertEqual(Registry(self.store).list_projects(),
                         [dict(patch, id=self.key, archived=False)])
        self.assertEqual(list(self.workspace.iterdir()), [])
        self.assertEqual(list(other.iterdir()), [])

    def test_archive_missing_workspace_and_restore(self):
        self.create()
        self.workspace.rmdir()
        self.registry.change("archive", self.key, {})
        self.assertEqual(self.registry.list_projects(), [])
        self.assertTrue(Registry(self.store).list_projects(True)[0]["archived"])
        for action, data in [("restore", {}), ("edit", {"name": "new"}),
                             ("create", self.data), ("archive", {})]:
            with self.assertRaises(ValueError):
                self.registry.change(action, self.key, data)
        self.workspace.mkdir()
        self.registry.change("restore", self.key, {})
        self.assertEqual(self.registry.list_projects()[0]["id"], self.key)

    def test_conflicts_and_atomicity(self):
        self.create()
        alias = self.root / "alias"
        alias.symlink_to(self.workspace)
        other = self.root / "second"
        other.mkdir()
        second = dict(self.data, workspace=str(other))
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            self.registry.change("create", self.key, second)
        with self.assertRaisesRegex(ValueError, "workspace already"):
            self.registry.change("create", "project_b", dict(second, workspace=str(alias)))
        self.registry.change("create", "project_b", second)
        before = self.registry.list_projects()
        with self.assertRaises(ValueError):
            self.registry.change("edit", "project_b", dict(name="Changed", workspace=str(alias)))
        self.assertEqual(self.registry.list_projects(), before)

    def test_invalid_inputs(self):
        for field, value in [("workspace", "/"), ("workspace", "relative"),
                             ("workspace", str(self.registry.path)),
                             ("workspace", str(self.root / "absent")),
                             ("owners", []), ("owners", ["a", "a"]), ("name", ""),
                             ("repository", "https://example.invalid/repo"),
                             ("settings", {"credential": "invalid"}), ("id", "project_z")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.registry.change("create", self.key, {**self.data, field: value})
        with self.assertRaises(ValueError):
            self.registry.change("create", "invalid", self.data)
        self.assertEqual(self.registry.list_projects(), [])

    def test_private_modes_and_symlinks(self):
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.registry.path.stat().st_mode & 0o777, 0o600)
        alias = self.root / "symlink"
        alias.symlink_to(self.store)
        with self.assertRaises(ValueError):
            Registry(alias)
        self.registry.path.chmod(0o644)
        with self.assertRaises(ValueError):
            Registry(self.store)

    def test_cli_separate_processes(self):
        def command(*args, data=None, code=0):
            result = subprocess.run([sys.executable, "-m", "acc.registry", *args],
                                    input=json.dumps(data), text=True, capture_output=True,
                                    env=dict(os.environ, HOME=str(self.root)))
            self.assertEqual(result.returncode, code)
            self.assertNotIn(str(self.root), result.stderr)
            return result.stdout.strip()

        key = command("create", data=self.data)
        self.assertRegex(key, "^project_[0-9a-f]{32}$")
        command("edit", key, data={"name": "Updated"})
        self.assertEqual(json.loads(command("list"))[0]["name"], "Updated")
        command("create", key, data=self.data, code=1)
        command("archive", key)
        self.assertEqual(json.loads(command("list")), [])
        self.assertTrue(json.loads(command("list", "--all"))[0]["archived"])
        command("restore", key)
        self.assertEqual(json.loads(command("list"))[0]["id"], key)
