"""Synthetic local fixtures only. Never read credentials or actual user data."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.check_privacy import inspect_text

SCANNER = Path(__file__).resolve().parents[1] / "scripts" / "check_privacy.py"


class Privacy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        for role in ("AUTHOR", "COMMITTER"):
            self.env["GIT_" + role + "_NAME"] = "Synthetic"
            self.env["GIT_" + role + "_EMAIL"] = "fixture@example.invalid"
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def check(self, scope, code, label="", hidden=()):
        result = subprocess.run([sys.executable, str(SCANNER), scope], cwd=self.root,
                                env=self.env, capture_output=True, text=True)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code)
        self.assertIn(label, output)
        for marker in hidden:
            self.assertNotIn(marker, output)

    def stage(self, name, data):
        (self.root / name).write_bytes(data)
        self.git("add", "--", name)

    def test_tokens_paths_and_telemetry(self):
        for value in [
            "ghp_" + "Z" * 36, "sk-" + "X" * 32, "Bearer " + "x" * 16,
            "-----BEGIN " + "PRIVATE KEY-----", "password" + "=synthetic",
            "https://" + "user:synthetic" + "@host.invalid",
            "/" + "Users/" + "fixture/work", "/" + "home/" + "fixture",
            "C:" + "/" + "Users/" + "fixture", "person" + "@test.invalid",
            '{"input_tokens"' + ':10}', '{"messages"' + ':[]}',
        ]:
            with self.subTest(category=value[:2]):
                self.assertTrue(inspect_text(value))

    def test_public_links_and_synthetic_addresses(self):
        self.assertFalse(inspect_text("https://github.com/users/famloggia/projects/1"))
        self.assertFalse(inspect_text("fixture@example.invalid"))

    def test_staged_bytes_not_working_copy(self):
        value = "ghp_" + "Z" * 36
        self.stage("sample", value.encode())
        (self.root / "sample").write_text("clean")
        self.check("index", 1, "credential=1", [value, "sample"])

    def test_file_names_and_binary(self):
        self.stage("private-name.log", b"sample")
        self.stage("image", b"\x00")
        self.check("index", 1, "private-file=1", ["private-name"])
        self.check("index", 1, "opaque=1")

    def test_symlink(self):
        (self.root / "link").symlink_to("missing")
        self.git("add", "link")
        self.check("index", 1, "unsupported-entry=1")

    def test_history_includes_deleted_data_and_authors(self):
        address = "fixture" + "@test.invalid"
        self.env["GIT_AUTHOR_EMAIL"] = address
        marker = "sk-" + "Z" * 32
        self.stage("sample", marker.encode())
        self.git("commit", "-qm", "first")
        self.env["GIT_AUTHOR_EMAIL"] = "fixture@example.invalid"
        self.stage("sample", b"clean")
        self.git("commit", "-qm", "second")
        self.check("head", 0, "findings=0")
        self.check("history", 1, "metadata-email=1", [address, marker])
        self.check("history", 1, "credential=1", [address, marker])

    def test_empty_or_unavailable_is_not_clean(self):
        self.check("index", 2)
        self.check("history", 2)
