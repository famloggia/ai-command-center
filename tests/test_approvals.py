import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from acc.approvals import DEMO, render


def model(raw=None):
    return json.loads(render(raw).split('id="model">')[1].split('</script>')[0])


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO.read_bytes())
        self.plan = self.data["plan"]

    def test_scopes_and_defaults(self):
        data = model()
        self.assertEqual((data["issue"], data["slot"], data["role"]), (1, 2, "developer"))
        self.assertEqual((data["ttl"], data["limit"]), (60, 3))
        self.assertEqual(data["scopes"], {"review": [], "read": ["inspect"],
                                          "draft": ["inspect", "draft"]})
        self.assertEqual(data["allowed"], ["inspect", "draft", "check"])

    def test_minimal_projection(self):
        page = render()
        self.assertIn("default-src 'none'", page)
        for marker in ("project_demo", "agent_dev", "agent_lead", "corr_", "session_",
                       "fetch(", "localStorage", "sessionStorage", " src=", "__SCRIPT__", "__MODEL__"):
            self.assertNotIn(marker, page)

    def test_requires_eligible_route(self):
        self.plan["grants"] = []
        with self.assertRaises(ValueError):
            render(json.dumps(self.data))

    def test_role_restrictions(self):
        self.plan["team"]["members"].append(dict(self.plan["team"]["members"][1],
                                                 role="qa", agent_id="agent_qa"))
        self.plan["tasks"][0]["operation"] = "test"
        self.plan["grants"][0].update(slot=3, capabilities=["test"])
        self.assertEqual(model(json.dumps(self.data))["allowed"], ["inspect", "check"])

    def test_invalid_limits(self):
        for key, values in (("ttl", [0, 3601, True]), ("limit", [0, 101, 2.5])):
            for value in values:
                with self.assertRaises(ValueError):
                    render(**{key: value})

    def test_reject_ambiguous_events(self):
        for events in ([], [{"seq": True, "action": "dispatch"}], self.data["events"]*2):
            self.data["events"] = events
            with self.assertRaises(ValueError):
                render(json.dumps(self.data))

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "existing.html"
            out.write_text("keep")
            result = subprocess.run([sys.executable, "-m", "acc.approvals", "--demo", str(out)],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(out.read_text(), "keep")
            self.assertNotIn(str(out).encode(), result.stderr)
