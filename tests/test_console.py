import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from acc.bridge import DEMO
from acc.console import LIMIT, snapshot
from acc.journal import journal


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()

    def test_readonly_path_and_query(self):
        with self.assertRaises(FileNotFoundError):
            snapshot(False, self.home)
        self.assertEqual(list(self.home.iterdir()), [])
        with journal(self.home):
            pass
        self.assertEqual(snapshot(False, self.home)["events"], [])
        with self.assertRaises(RuntimeError), journal(self.home, readonly=True) as history:
            history.reserve(DEMO)

    def test_live_updates_scope_and_privacy(self):
        with journal(self.home) as history:
            stream = history.collector(DEMO)
            stream.emit("start", "marker")
            first = snapshot(False, self.home)
            for session in (replace(DEMO.session, project_id="project_other"),
                            replace(DEMO.session, session_id="session_other"),
                            replace(DEMO.session, agent_id="agent_other")):
                history.collector(replace(DEMO, session=session, correlation_id="corr_" +
                                          session.project_id[-1] + session.session_id[-1] +
                                          session.agent_id[-1])).emit("error", "denied")
            stream.emit("stderr", "private-fixture")
            stream.emit("end", 1)
            history.db.execute("UPDATE marker_events_v1 SET detail='private-fixture' WHERE kind='stderr'")
            history.db.commit()
            second = snapshot(False, self.home)
        self.assertEqual(first["events"], second["events"][:1])
        self.assertEqual([r["kind"] for r in second["events"]], ["start", "stderr", "end"])
        self.assertEqual(sum(r["gap"] for r in second["events"]), 0)
        self.assertNotIn("private-fixture", json.dumps(second))
        self.assertNotIn(DEMO.task_id, json.dumps(second))
        self.assertEqual(len({r["task"] for r in second["events"]}), 1)
        self.assertEqual(datetime.fromisoformat(second["events"][0]["time"]).tzinfo, timezone.utc)

    def test_gap_is_per_attempt(self):
        with journal(self.home) as history:
            stream = history.collector(DEMO)
            stream.emit("start", "marker")
            stream.emit("stdout", "acc-ready")
            stream.emit("end", 0)
            history.db.execute("DELETE FROM marker_events_v1 WHERE position=2")
            history.db.commit()
        self.assertEqual([r["gap"] for r in snapshot(False, self.home)["events"]], [0, 1])

    def test_clipped_window(self):
        with journal(self.home) as history:
            history.collector(DEMO).emit("start", "marker")
            for pos in range(2, LIMIT + 5):
                history.db.execute("""INSERT INTO marker_events_v1 SELECT NULL,project,correlation,
                    session,agent,issue,task,?,observed,'stdout','acc-ready'
                    FROM marker_events_v1 WHERE id=1""", (pos,))
            history.db.commit()
        page = snapshot(False, self.home)
        self.assertTrue(page["truncated"])
        self.assertEqual(len(page["events"]), LIMIT)
        self.assertFalse(any(row["gap"] for row in page["events"]))

    def test_demo_moves_without_reading_real_storage(self):
        with patch("acc.console.journal", side_effect=AssertionError):
            a = snapshot(True, now=datetime.fromtimestamp(1800000000, timezone.utc))
            b = snapshot(True, now=datetime.fromtimestamp(1800000002, timezone.utc))
        self.assertEqual(b["events"][-1]["id"], a["events"][-1]["id"] + 1)
        self.assertEqual(len(a["channels"]), 3)
        self.assertEqual(sum(r["gap"] for r in b["events"]), 1)

    def test_http_boundaries(self):
        proc = subprocess.Popen([sys.executable, "-u", "-m", "acc.portfolio", "--demo", "--port", "0"],
                                stdout=subprocess.PIPE, text=True)
        try:
            url = proc.stdout.readline().strip()
            conn = HTTPConnection(url.split("//")[1].strip("/"), timeout=3)
            def get(path, status, **headers):
                conn.request("GET", path, headers=headers)
                reply = conn.getresponse()
                body = reply.read()
                self.assertEqual(reply.status, status)
                if status == 200:
                    self.assertEqual(reply.getheader("Cache-Control"), "no-store")
                return body
            self.assertIn(b'href="/console"', get("/", 200))
            self.assertIn(b'Console eventi', get("/console", 200))
            get("/events", 403)
            auth = {"X-ACC-Console": "1"}
            get("/events", 403, Host="wrong.invalid", **auth)
            get("/events", 403, **auth, **{"Sec-Fetch-Site": "cross-site"})
            get("/events?project=other", 404, **auth)
            self.assertTrue(json.loads(get("/events", 200, **auth))["demo"])
            self.assertIn(b'href="/usage"', get("/", 200))
            self.assertIn(b'Consumi e risorse', get("/usage", 200))
            usage = {"X-ACC-Usage": "1"}
            get("/usage-data", 403)
            get("/usage-data", 403, Host="wrong.invalid", **usage)
            get("/usage-data", 403, **usage, **{"Sec-Fetch-Site": "cross-site"})
            for query in ("period=365", "period=7&period=14", "pid=1", "project=other"):
                get("/usage-data?" + query, 400, **usage)
            data = json.loads(get("/usage-data?project=Aurora&session=Verifica&period=7", 200, **usage))
            self.assertTrue(data["demo"])
            self.assertEqual(len(data["trend"]), 7)
            conn.close()
        finally:
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
