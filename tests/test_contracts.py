import json
import unittest
from pathlib import Path

from contracts.v1 import read_export

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic.jsonl"


def load(rows):
    return read_export(map(json.dumps, rows))


class Contracts(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in FIXTURE.read_text().splitlines()]

    def test_replay_even_after_completion(self):
        records, gaps = load(self.rows + self.rows)
        self.assertEqual(len(records), 14)
        self.assertFalse(gaps)

    def test_conflicting_replay(self):
        with self.assertRaisesRegex(ValueError, "conflicting replay"):
            load(self.rows + [dict(self.rows[5], phase="fail")])

    def test_duplicate_field(self):
        with self.assertRaisesRegex(ValueError, "duplicate field"):
            read_export(['{"id":"a","id":"b"}'])

    def test_required_fields(self):
        for i, row in enumerate(self.rows[:7]):
            for key in row:
                with self.subTest(kind=row["kind"], field=key), self.assertRaises(ValueError):
                    load(self.rows[:i] + [{k: v for k, v in row.items() if k != key}])

    def test_invalid_values(self):
        for i, changes in [
            (0, dict(version=True)), (0, dict(version=2)), (0, dict(version=1.0)),
            (0, dict(id="agent_wrong")), (0, dict(timestamp="2026-02-29T00:00:00Z")),
            (0, dict(timestamp="2026-01-01T00:00:00")), (1, dict(role="owner")),
            (2, dict(agent_id="agent_unknown")), (3, dict(number=True)),
            (4, dict(raw="synthetic")), (4, dict(correlation_id="")),
            (5, dict(timestamp="2026-01-01T00:00:00Z")), (5, dict(task_id="task_other")),
            (5, dict(correlation_id="corr_missing")), (6, dict(revision="short")),
            (6, dict(event_id="event_a1")), (9, dict(agent_id="agent_a")),
            (11, dict(session_id="session_a")), (11, dict(issue_id="issue_a")),
            (11, dict(task_id="task_a")), (11, dict(correlation_id="corr_a")),
            (13, dict(event_id="event_a2")),
        ]:
            with self.subTest(index=i, changes=changes), self.assertRaises(ValueError):
                load(self.rows[:i] + [dict(self.rows[i], **changes)])

    def test_duplicate_issue_or_terminal(self):
        for i in [3, 5]:
            with self.subTest(index=i), self.assertRaises(ValueError):
                load(self.rows + [dict(self.rows[i], id=self.rows[i]["id"] + "copy")])

    def test_visible_gap(self):
        self.assertEqual(load(self.rows[:5])[1], {"corr_a"})

    def test_failure_is_terminal(self):
        self.rows[5]["phase"] = "fail"
        self.assertFalse(load(self.rows)[1])

    def test_evidence_issue_consistency(self):
        other = dict(self.rows[3], id="issue_other", number=2)
        with self.assertRaisesRegex(ValueError, "matching terminal"):
            load(self.rows[:6] + [other, dict(self.rows[6], issue_id="issue_other")])
