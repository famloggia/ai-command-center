import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from http.client import HTTPConnection
from pathlib import Path

from acc.portfolio import observe, portfolio, render
from acc.registry import Registry
from acc.storage import publish, recover


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.reg = Registry(self.root / "private")
        for letter in ("a", "b"):
            directory = self.root / letter
            directory.mkdir()
            self.reg.change("create", "project_" + letter, dict(
                name=letter, repository="studio/" + letter, owners=["private-owner"],
                workspace=str(directory)))
        self.now = datetime(2026, 12, 31, tzinfo=timezone.utc)
        self.data = dict(observed="2026-12-30T00:00:00Z", release="R1", agents=0,
                         items=[dict(id=1, eligible=True, release="R1", state="DONE",
                                     verified=True, revision="a"*40)])

    def test_isolation_reopen_and_backup(self):
        observe(self.reg, "project_a", self.data, self.now)
        sample = dict(self.data, observed="2026-12-29T00:00:00Z", items=[])
        observe(self.reg, "project_a", sample, self.now)
        rows = portfolio(Registry(self.reg.path.parent))
        a, b = sorted(rows, key=lambda x: x["name"])
        self.assertEqual((a["agents"], a["percent"], a["delta"]), (0, 100, 1))
        self.assertIsNone(b["agents"])
        self.assertIsNone(b["total"])
        with self.reg.connection() as db:
            publish(db, self.root / "copy")
        recover(self.root / "copy", self.root / "new")
        self.assertEqual(rows, portfolio(Registry(self.root / "new")))

    def test_invalid_or_archived_observations(self):
        for changes in (dict(agents=True), dict(agents=-1), dict(extra="x"),
                        dict(observed="2030-01-01T00:00:00Z"), dict(items=[{}])):
            with self.assertRaises(ValueError):
                observe(self.reg, "project_a", dict(self.data, **changes), self.now)
        self.reg.change("archive", "project_a", {})
        with self.assertRaises(ValueError):
            observe(self.reg, "project_a", self.data, self.now)

    def test_minimal_escaped_payload(self):
        marker = "</script><b>sample</b>"
        self.reg.change("edit", "project_b", {"name": marker})
        html = render(portfolio(self.reg), False).decode()
        self.assertNotIn(marker, html)
        self.assertNotIn("private-owner", html)
        self.assertNotIn(str(self.root), html)
        self.assertIn("u003c/script>", html)

    def test_loopback_demo_is_separate(self):
        proc = subprocess.Popen([sys.executable, "-u", "-m", "acc.portfolio",
                                 "--demo", "--port", "0"], stdout=subprocess.PIPE,
                                text=True, env=dict(os.environ, HOME=str(self.root)))
        try:
            url = proc.stdout.readline().strip()
            self.assertTrue(url.startswith("http://127.0.0.1:"))
            conn = HTTPConnection(url.split("//")[1].strip("/"), timeout=3)
            conn.request("GET", "/")
            reply = conn.getresponse()
            self.assertEqual(reply.getheader("Cache-Control"), "no-store")
            self.assertIn(b"Aurora", reply.read())
            conn.request("GET", "/health")
            health = conn.getresponse()
            self.assertEqual(health.status, 200)
            self.assertEqual(health.read(), b'{"status":"ok"}')
            conn.request("GET", "/health", headers={"Host": "invalid.example"})
            self.assertEqual(conn.getresponse().status, 403)
            conn.close()
            self.assertFalse((self.root / ".ai-command-center").exists())
        finally:
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
