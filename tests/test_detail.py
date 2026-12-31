import unittest

from acc.portfolio import demo, observe, portfolio, render
import test_portfolio


class DetailTests(unittest.TestCase):
    def setUp(self):
        fixture = test_portfolio.PortfolioTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        self.reg, self.now = fixture.reg, fixture.now
        self.sample = dict(fixture.data, agents=1, roster=["alpha"], sessions=2, tokens=0)

    def test_scoped_history_and_metrics(self):
        observe(self.reg, "project_a", self.sample, self.now)
        observe(self.reg, "project_b", dict(self.sample, items=[], roster=["beta"]), self.now)
        self.reg.change("archive", "project_b", {})
        a, b = sorted(portfolio(self.reg), key=lambda row: row["name"])
        self.assertEqual(a["roster"], ["alpha"])
        self.assertTrue(a["backlog"][0]["accepted"])
        self.assertEqual(a["tokens"], 0)
        self.assertEqual(b["backlog"], [])
        self.assertEqual(b["roster"], ["beta"])
        self.assertNotIn("Archiviazione", str(a))
        self.assertIn("Archiviazione", str(b))
        self.assertNotIn(b"a"*40, render([a, b], False))

    def test_reject_ambiguous_or_raw_input(self):
        for changes in [dict(roster=[]), dict(roster=["a b"]), dict(tokens=-1),
                        dict(sessions=True), dict(agents=2, roster=["a", "a"]),
                        dict(transcript="example")]:
            with self.assertRaises(ValueError):
                observe(self.reg, "project_a", dict(self.sample, **changes), self.now)

    def test_empty_unknown_and_demo(self):
        rows = {r["name"]: r for r in demo(self.now)}
        self.assertIsNone(rows["Lumen"]["backlog"])
        self.assertEqual(rows["Forma"]["backlog"], [])
        self.assertEqual(rows["Delta"]["roster"], [])
        self.assertEqual(len(rows["Aurora"]["backlog"]), 24)
