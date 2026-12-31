"""Install only inside fresh private fixtures."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.check_install import FLAGS, ROOT, build, run


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.archive = Path(tmp.name).resolve() / "kit.pyz"
        build(cls.archive)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.app = self.base / "ai-command-center"

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, *FLAGS, *args], cwd=self.base, timeout=10,
                                env={"HOME": str(self.base)}, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        return result

    def install(self):
        self.cli(self.archive, "install", self.base)

    def test_isolated_lifecycle(self):
        evidence = run()
        self.assertEqual(evidence["loopback_routes"], 8)
        self.assertTrue(evidence["catalog_preserved"])
        self.assertEqual(evidence["reinstall"], "pass")
        self.assertFalse(evidence["fresh_os"])

    def test_wrong_digest_prevents_launch(self):
        with self.assertRaisesRegex(ValueError, "different archive"):
            run(self.archive, "0" * 64)

    def test_archive_scope(self):
        with zipfile.ZipFile(self.archive) as z:
            lock = json.loads(z.read("runtime.lock.json"))
            self.assertEqual(lock["packages"], [])
            self.assertEqual(set(z.namelist()), set(lock["files"]) | {"__main__.py", "runtime.lock.json"})
            self.assertTrue(all(name.startswith(("acc/", "contracts/")) or name in {
                "tests/fixtures/dispatch.json", "tests/fixtures/sizing.json",
                "settings.example.json", "run.py"} for name in lock["files"]))

    def test_builder_never_replaces_output(self):
        target = self.base / "existing"
        target.write_bytes(b"keep")
        self.cli(ROOT / "distribution/build.py", target, ok=False)
        self.assertEqual(target.read_bytes(), b"keep")

    def test_changed_payload_refused_before_install(self):
        archive = self.base / "changed.pyz"
        with zipfile.ZipFile(self.archive) as src, zipfile.ZipFile(archive, "w") as dest:
            for name in src.namelist():
                dest.writestr(name, b"changed" if name == "run.py" else src.read(name))
        self.cli(archive, "install", self.base, ok=False)
        self.assertFalse(self.app.exists())

    def test_permissions(self):
        self.install()
        for path in (self.app, *self.app.rglob("*")):
            self.assertEqual(path.stat().st_mode & 0o777, 0o700 if path.is_dir() else 0o600)
        self.app.chmod(0o755)
        self.cli(self.archive, "verify", self.base, ok=False)

    def test_shared_or_aliased_base(self):
        shared = self.base / "shared"
        shared.mkdir()
        shared.chmod(0o755)
        alias = self.base / "alias"
        alias.symlink_to(self.base)
        for directory in (shared, alias, "."):
            self.cli(self.archive, "install", directory, ok=False)
        self.assertFalse(self.app.exists())

    def test_existing_install_preserved(self):
        self.install()
        self.cli(self.archive, "install", self.base, ok=False)
        self.cli(self.archive, "verify", self.base)

    def test_changed_or_extra_files_block_retirement(self):
        self.install()
        extra = self.app / "user-file"
        extra.write_text("keep")
        self.cli(self.archive, "uninstall", self.base, ok=False)
        self.assertEqual(extra.read_text(), "keep")
        extra.rename(self.base / "preserved")
        launcher = self.app / "run.py"
        launcher.write_text("modified")
        self.cli(self.archive, "uninstall", self.base, ok=False)
        self.assertEqual(launcher.read_text(), "modified")

    def test_replaced_link_refused(self):
        self.install()
        launcher = self.app / "run.py"
        original = launcher.rename(self.base / "original")
        launcher.symlink_to(original)
        self.cli(self.archive, "uninstall", self.base, ok=False)
        self.assertTrue(launcher.is_symlink())

    def test_shared_inode_refused(self):
        self.install()
        os.link(self.app / "run.py", self.base / "shared")
        self.cli(self.archive, "uninstall", self.base, ok=False)
        self.assertTrue(self.app.exists())

    def test_uninstall_is_reversible(self):
        self.install()
        self.cli(self.archive, "uninstall", self.base)
        self.assertFalse(self.app.exists())
        saved, = self.base.glob("retired-*/ai-command-center")
        saved.rename(self.app)
        self.cli(self.archive, "verify", self.base)

    def test_settings(self):
        self.install()
        settings = self.base / "settings.json"
        args = self.app / "run.py", "--config", settings, "--check"
        settings.write_text('{"version":1,"port":8765}')
        self.assertIn(b"demo", self.cli(*args).stdout)
        for value in ('{"version":1,"port":true}', '{"version":1,"port":1,"port":2}',
                      '{"version":1,"port":65536}', '{"version":1,"port":0,"host":"private-canary"}',
                      "x"*4097):
            settings.write_text(value)
            self.assertNotIn(b"private-canary", self.cli(*args, ok=False).stderr)
        self.assertFalse((self.base / ".ai-command-center").exists())

    def test_store_must_stay_outside_install(self):
        self.install()
        self.cli(self.app / "run.py", "--private-store", self.app / "data", "--check", ok=False)
        self.assertFalse((self.app / "data").exists())
