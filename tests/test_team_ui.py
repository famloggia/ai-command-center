import http.client
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlsplit

from acc.team_ui import DEMO, render
from acc.approvals import render as render_approvals


def payload(page):
    return json.loads(page.split('id="scenario">')[1].split('</script>')[0])


class TeamEditor(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO.read_bytes())

    def test_demo(self):
        page = render()
        plan = payload(page)
        self.assertTrue(plan["demo"])
        self.assertEqual(plan["ceiling"], 5000)
        self.assertEqual(plan["sizing"]["recommended_developers"], 1)
        self.assertEqual(plan["sizing"]["alternatives"][1]["excluded_by"], ["owner_limit"])
        self.assertIn("default-src 'none'", page)
        for marker in ("fetch(", "localStorage", "sessionStorage", " src=", "__SCRIPT__"):
            self.assertNotIn(marker, page)

    def test_private_projection(self):
        self.data["team"]["members"][1]["lifetime"] = "temporary"
        page = render(json.dumps(self.data))
        self.assertFalse(payload(page)["demo"])
        self.assertEqual(payload(page)["lives"]["developer"], "temporary")
        for value in ("agent_dev", "project_demo", "agent_lead"):
            self.assertNotIn(value, page)

    def test_incomplete(self):
        self.data["work"]["token_budget"] = None
        plan = payload(render(json.dumps(self.data)))
        self.assertIsNone(plan["ceiling"])
        self.assertTrue(plan["sizing"]["provisional"])

    def test_bad_inputs(self):
        for raw in ('{"team":0,"team":1}', '[]', '{}'):
            with self.assertRaises(ValueError):
                render(raw)
        self.data["work"]["token_budget"] = 2 ** 53
        with self.assertRaises(ValueError):
            render(json.dumps(self.data))

    def test_ambiguous_group(self):
        members = self.data["team"]["members"]
        members.append(dict(members[1], agent_id="agent_second", lifetime="temporary"))
        with self.assertRaisesRegex(ValueError, "ambiguous group"):
            render(json.dumps(self.data))

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "existing.html"
            out.write_text("keep")
            result = subprocess.run([sys.executable, "-m", "acc.team_ui", "--demo", str(out)],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(out.read_text(), "keep")

    def test_local_read_only(self):
        with subprocess.Popen([sys.executable, "-m", "acc.portfolio", "--demo", "--port", "0"],
                              stdout=subprocess.PIPE, text=True) as server:
            try:
                url = urlsplit(server.stdout.readline().strip())
                self.assertEqual(url.hostname, "127.0.0.1")
                for method, path, status in (("GET", "/team", 200), ("GET", "/team?x", 404),
                                             ("POST", "/team", 501), ("GET", "/approvals", 200),
                                             ("GET", "/approvals?x", 404), ("POST", "/approvals", 501)):
                    conn = http.client.HTTPConnection(url.netloc, timeout=5)
                    try:
                        conn.request(method, path)
                        response = conn.getresponse()
                        self.assertEqual(response.status, status)
                        if status == 200:
                            expected = render() if path == "/team" else render_approvals()
                            self.assertEqual(response.read(), expected.encode())
                    finally:
                        conn.close()
            finally:
                server.terminate()
