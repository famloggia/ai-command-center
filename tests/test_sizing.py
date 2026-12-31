import json
import subprocess
import sys
import unittest
from pathlib import Path

from acc.sizing import parse, recommend
from acc.team import from_dict

RAW = Path("tests/fixtures/sizing.json").read_bytes()


class SizingTests(unittest.TestCase):
    def setUp(self):
        data = json.loads(RAW)
        self.team = from_dict(data["team"])
        self.work = data["work"]
        self.work["owner_limit"] = 3

    def assess(self, **overrides):
        return recommend(self.team, dict(self.work, **overrides))

    def test_owner_limit_wins_over_faster_option(self):
        result = parse(RAW)
        self.assertEqual(result["recommended_developers"], 1)
        self.assertEqual(result["current_developers"], 1)
        self.assertEqual(result["alternatives"][1]["excluded_by"], ["owner_limit"])
        self.assertIn("proprietario", result["rationale"])

    def test_diamond_and_coordination(self):
        result = self.assess()
        self.assertEqual((result["waves"], result["dependency_edges"], result["peak_parallel_tasks"]), (3, 4, 2))
        self.assertEqual(result["recommended_developers"], 2)
        one, two, three = result["alternatives"]
        self.assertEqual([one["points"], two["points"], three["points"]], [14, 11, 13])
        self.assertEqual(two["tokens"], [2800, 4500])
        self.assertEqual(three["coordination_points"], 3)
        self.assertEqual(three["excluded_by"], ["cpu_slots", "memory", "token_budget"])

    def test_dependency_chain(self):
        self.work["tasks"][2]["depends"] = [2]
        result = self.assess()
        self.assertEqual(result["peak_parallel_tasks"], 1)
        self.assertEqual(result["recommended_developers"], 1)

    def test_serial_and_high_risk(self):
        for change in ({"parallel": False}, {"risk": "high"}):
            tasks = [dict(t, **change) for t in self.work["tasks"]]
            result = self.assess(tasks=tasks)
            self.assertEqual(result["serial_points"], 14)
            self.assertEqual(result["recommended_developers"], 1)

    def test_tie_prefers_smaller_plan(self):
        self.assertEqual(self.assess(pair_points=4)["recommended_developers"], 1)

    def test_each_limit_is_binding(self):
        for changes in (dict(cpu_slots=1), dict(free_mib=1535), dict(token_budget=4499)):
            self.assertEqual(self.assess(**changes)["recommended_developers"], 1)
        self.assertEqual(self.assess(token_budget=4500, free_mib=1536)["recommended_developers"], 2)

    def test_zero_is_not_missing(self):
        for changes in (dict(cpu_slots=0), dict(free_mib=0), dict(token_budget=0), dict(owner_limit=0)):
            result = self.assess(**changes)
            self.assertIsNone(result["recommended_developers"])
            self.assertFalse(result["missing"])

    def test_incomplete_resources(self):
        for field in ("token_budget", "worker_mib", "free_mib", "cpu_slots"):
            result = self.assess(**{field: None})
            self.assertTrue(result["provisional"])
            self.assertEqual(result["missing"], [field])
            self.assertEqual(result["recommended_developers"], 1)

    def test_partial_tokens_are_not_totals(self):
        self.work["tasks"][0]["tokens"] = None
        result = self.assess()
        self.assertEqual(result["missing"], ["task_tokens"])
        self.assertIsNone(result["alternatives"][0]["tokens"])
        self.assertIsNone(self.assess(token_budget=1)["recommended_developers"])

    def test_order_and_repeated_candidates_do_not_matter(self):
        self.assertEqual(self.assess(), self.assess(tasks=self.work["tasks"][::-1], sizes=[3, 3]))
        self.assertEqual([a["developers"] for a in self.assess(sizes=[])["alternatives"]], [1, 2])

    def test_invalid_graph(self):
        for changes in (dict(id=2), dict(depends=[999]), dict(depends=[2]), dict(depends=[1]), dict(depends=[4, 4])):
            tasks = self.work["tasks"].copy()
            tasks[0] = dict(tasks[0], **changes)
            with self.assertRaises(ValueError):
                self.assess(tasks=tasks)

    def test_invalid_project_and_limits(self):
        for changes in (dict(project_id="project_other"), dict(worker_mib=0), dict(tasks=[]),
                        dict(owner_limit=True), dict(sizes=[0]), dict(pair_points=-1), dict(run=True)):
            with self.assertRaises(ValueError):
                self.assess(**changes)

    def test_invalid_task_metadata(self):
        for change in (dict(tokens=[10, 4]), dict(tokens=[True, 1]), dict(points=0),
                       dict(risk="unknown"), dict(parallel=1), dict(command="invalid")):
            with self.assertRaises(ValueError):
                self.assess(tasks=[dict(self.work["tasks"][0], **change)])

    def test_cli_redaction_and_duplicate_keys(self):
        command = [sys.executable, "-m", "acc.sizing"]
        ok = subprocess.run(command, input=RAW, capture_output=True, check=True)
        self.assertEqual(json.loads(ok.stdout)["mode"], "plan-only")
        self.assertNotIn(b"project_demo", ok.stdout)
        self.assertNotIn(b"agent_dev", ok.stdout)
        bad = subprocess.run(command, input=RAW.replace(b'"work":', b'"work":0,"work":'), capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertNotIn(b"project_demo", bad.stdout + bad.stderr)
