import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from acc.effectiveness import assess
from scripts.check_effectiveness import benchmark

DEMO = Path(__file__).parent / "fixtures" / "effectiveness.json"


class EffectivenessTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(DEMO.read_bytes())
        self.run_data = self.data["run"]

    def report(self):
        return assess(json.dumps(self.data))

    def test_simulated_comparison(self):
        result = self.report()
        self.assertEqual(result["mode"], "simulation")
        self.assertTrue(result["separate_roles_recorded"])
        self.assertFalse(result["independent_identity_verified"])
        self.assertEqual(result["metrics"]["throughput_change_pct"], -20)
        self.assertEqual(result["metrics"]["cpu_delta_ms"], 200)
        self.assertEqual(result["metrics"]["next_elapsed_ms"], 5000)
        self.assertEqual(result["next_token_estimate_high"], 4500)
        self.assertEqual(result["usage"], "above")
        self.assertEqual(result["original_plan"], 2)
        self.assertEqual(result["suggested_developers"], 1)
        self.assertFalse(result["parallel_execution_verified"])
        self.assertFalse(result["activation_authorized"])

    def test_missing_is_unknown(self):
        self.data.update(mode="operator_record", reviews=[])
        self.run_data["tokens"] = None
        self.data["delivery"]["events"] = []
        result = self.report()
        self.assertIn("missing_revision_check", result["advice"])
        self.assertFalse(result["separate_roles_recorded"])
        self.assertEqual(result["usage"], "unknown")
        self.assertIsNone(result["next_token_estimate_high"])
        self.assertEqual(result["suggested_developers"], 1)
        self.assertFalse(result["activation_authorized"])

    def test_wrong_role_or_source(self):
        for key, value in (("agent_id", "agent_dev"), ("agent_id", "agent_reviewer"),
                           ("source", "runs/2"), ("source", "runs/3"), ("source", "issues/35"),
                           ("revision", "b"*40), ("role", "developer")):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                data = json.loads(DEMO.read_bytes())
                data["reviews"][0][key] = value
                assess(json.dumps(data))

    def test_no_delegated_review(self):
        self.data["team"]["members"][-1].update(parent_id="agent_dev", subagent=True)
        with self.assertRaises(ValueError):
            self.report()

    def test_duplicated_review(self):
        self.data["reviews"] *= 2
        with self.assertRaises(ValueError):
            self.report()

    def test_no_reused_checks(self):
        self.data["delivery"]["events"][0]["source"] = "runs/1"
        with self.assertRaises(ValueError):
            self.report()

    def test_review_failure_blocks(self):
        self.data["reviews"][0]["result"] = "fail"
        self.assertIsNone(self.report()["suggested_developers"])

    def test_check_failure_blocks(self):
        self.data["delivery"]["events"][0]["result"] = "fail"
        self.assertIsNone(self.report()["suggested_developers"])

    def test_owner_limit_and_unknown_capacity(self):
        self.data["work"]["owner_limit"] = 0
        self.assertIsNone(self.report()["suggested_developers"])
        self.data["work"].update(owner_limit=1, cpu_slots=None)
        self.assertIsNone(self.report()["suggested_developers"])

    def test_usage_boundaries(self):
        for value, expected in ((0, "below"), (2500, "within"), (4200, "within"), (5001, "above")):
            self.run_data["tokens"] = value
            self.assertEqual(self.report()["usage"], expected)
        self.assertIsNone(self.report()["suggested_developers"])

    def test_scope_and_invalid_values(self):
        for key, value in (("revision", "b"*40), ("agent_id", "agent_qa"), ("completed", [1, 2]),
                           ("completed", [1, 2, 3, 4, 4]), ("tokens", True), ("parallel", True)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                data = json.loads(DEMO.read_bytes())
                data["run"][key] = value
                assess(json.dumps(data))

    def test_zero_time_and_duplicate_keys(self):
        self.run_data["sample"]["elapsed_ms"] = 0
        with self.assertRaises(ValueError):
            self.report()
        with self.assertRaises(ValueError):
            assess('{"mode":"simulation","mode":"operator_record"}')

    def test_privacy(self):
        output = json.dumps(self.report())
        for name in ("agent_dev", "project_demo", "agent_qa", "agent_reviewer"):
            self.assertNotIn(name, output)
        bad = subprocess.run([sys.executable, "-m", "acc.effectiveness"], input=b'{"private_input":1}',
                             capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertNotIn(b"private_input", bad.stderr)

    @patch("scripts.check_effectiveness.revision", return_value="a"*40)
    @patch("scripts.check_effectiveness.measure", side_effect=[(["a"], {}), (["b"], {})])
    def test_changed_batch(self, measure, revision):
        with self.assertRaises(SystemExit):
            benchmark()

    @patch("scripts.check_effectiveness.revision", side_effect=["a"*40, "b"*40])
    @patch("scripts.check_effectiveness.measure", return_value=(["a"], {}))
    def test_changed_revision(self, measure, revision):
        with self.assertRaises(SystemExit):
            benchmark()
