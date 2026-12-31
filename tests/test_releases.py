import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from acc.progress import STATES
from acc.releases import ORDER, render, summarize

SOURCE = Path("docs/snapshots/032.json")


def sample():
    return json.loads(SOURCE.read_text())


class DeliveryTests(unittest.TestCase):
    def test_snapshot_totals(self):
        groups = dict(summarize(sample())[0])
        self.assertEqual(len(groups), 10)
        plan = groups["Piano"]
        self.assertEqual((plan["done"], plan["total"], plan["remaining"], plan["percent"]),
                         (27, 48, 21, 56.2))
        self.assertEqual(groups["Iterazione 032"]["keys"], [27, 28])
        self.assertEqual(groups["R4"]["percent"], 50)
        self.assertEqual(groups["R4"]["counts"]["VERIFY"], 1)
        self.assertEqual(sum(bool(d) for d in plan["waiting"].values()), 17)
        self.assertEqual(plan["waiting"][48], [43, 44, 46, 47])

    def test_all_states_separate_from_dependencies(self):
        data = sample()
        for row, state in zip(data["items"], ORDER):
            row["state"] = state
        group = summarize(data)[0][0][1]
        self.assertEqual(set(group["counts"]), STATES)
        self.assertEqual(sum(group["counts"].values()), 48)
        self.assertEqual(group["active"], 1)
        self.assertEqual(group["counts"]["BLOCKED"], 1)

    def test_unverified_dependency_cross_release(self):
        data = sample()
        del data["items"][12]["revision"]
        groups = dict(summarize(data)[0])
        self.assertEqual(groups["R2"]["percent"], 83.3)
        self.assertEqual(groups["R2"]["unverified"], 1)
        self.assertEqual(groups["R5"]["waiting"][31], [13])

    def test_unknown_status_and_external_dependency(self):
        data = sample()
        data["items"][27].update(state=None, depends=[99])
        group = summarize(data)[0][1][1]
        self.assertEqual(group["unknown"], 1)
        self.assertEqual(group["waiting"][28], [99])
        self.assertEqual(group["remaining"], 1)

    def test_leaf_scope_precedes_filter(self):
        data = sample()
        data["items"][7]["parent"] = 1
        data["items"][8]["eligible"] = False
        groups = dict(summarize(data)[0])
        self.assertEqual(groups["R0"]["total"], 5)
        self.assertEqual(groups["R1"]["total"], 5)
        self.assertEqual(groups["Piano"]["total"], 46)

    def test_no_percentage_for_empty_scope(self):
        data = sample()
        data.update(focus=[], items=[])
        self.assertIsNone(summarize(data)[0][0][1]["percent"])
        self.assertNotIn("100%", render(data).split("<main>")[1])

    def test_bad_focus(self):
        for focus in ([27, 27], [True], [999]):
            with self.assertRaises(ValueError):
                summarize(dict(sample(), focus=focus))

    def test_invalid_dependencies(self):
        for values in ([28], [1, 1], [True], ["2"]):
            data = sample()
            data["items"][27]["depends"] = values
            with self.assertRaises(ValueError):
                summarize(data)

    def test_safe_links_and_escaping(self):
        data = sample()
        data["items"][27].update(title="<script>bad()</script>", release="<test>")
        html = render(data)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;test&gt;", html)
        self.assertIn("/issues/28", html)
        self.assertIn("/commit/" + data["items"][26]["revision"], html)
        self.assertIn("default-src 'none'", html)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "dashboard.html"
            command = [sys.executable, "-m", "acc.releases", str(SOURCE), str(out)]
            subprocess.run(command, check=True)
            self.assertEqual(out.read_text(), render(sample()))
            out.write_text("existing fixture")
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(out.read_text(), "existing fixture")
