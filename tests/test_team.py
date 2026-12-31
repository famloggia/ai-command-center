import json
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

from acc.adapter import Session
from acc.team import Member, Team, parse
from contracts.v1 import validate

FIXTURE = Path("tests/fixtures/team.json").read_bytes()
LEAD, DEV, QA = parse(FIXTURE).members


class TeamTests(unittest.TestCase):
    def test_minimal_plan(self):
        team = Team("project_demo", (LEAD, DEV))
        self.assertEqual(team.preview()["counts"]["developer"], 1)
        self.assertEqual(team.preview()["members"][1]["parent"], 1)
        self.assertFalse(any(m.subagent for m in team.members))

    def test_multiple_planned_developers(self):
        second = replace(DEV, agent_id="agent_two", lifetime="temporary")
        team = Team("project_demo", (second, LEAD, DEV))
        self.assertEqual(team.preview()["counts"]["developer"], 2)
        self.assertEqual(team.preview()["members"][0]["parent"], 2)

    def test_specialists_and_contract_compatibility(self):
        project = "project_demo"
        stamp = "2026-12-31T00:00:00Z"
        rows = {project: dict(kind="project", timestamp=stamp)}
        for role in ("qa", "reviewer", "security", "devops"):
            member = replace(QA, role=role)
            self.assertEqual(member.contract_role, "specialist")
            team = Team(project, (LEAD, DEV, member))
            self.assertEqual(team.preview()["counts"][role], 1)
            for m in team.members:
                validate(dict(version=1, kind="agent", project_id=project, timestamp=stamp,
                              id=m.agent_id, role=m.contract_role), rows)

    def test_nested_and_out_of_order(self):
        child = Member("agent_child", "security", "temporary", QA.agent_id, True)
        team = Team("project_demo", (child, QA, DEV, LEAD))
        self.assertEqual([r["parent"] for r in team.preview()["members"]], [2, 3, 4, None])

    def test_root_and_developer_required(self):
        other = replace(LEAD, agent_id="agent_other")
        for members in ((), (DEV,), (LEAD,), (LEAD, DEV, other), (LEAD, replace(QA, parent_id=LEAD.agent_id))):
            with self.assertRaises(ValueError):
                Team("project_demo", members)

    def test_bad_roots(self):
        for changes in (dict(parent_id=DEV.agent_id), dict(subagent=True)):
            with self.assertRaises(ValueError):
                replace(LEAD, **changes)

    def test_orphans_and_cycles(self):
        for parent in ("agent_missing", QA.agent_id):
            with self.assertRaises(ValueError):
                Team("project_demo", (LEAD, DEV, replace(QA, parent_id=parent)))
        with self.assertRaises(ValueError):
            Team("project_demo", (LEAD, replace(DEV, parent_id=QA.agent_id, subagent=True), QA))

    def test_unique_and_immutable(self):
        with self.assertRaises(ValueError):
            Team("project_demo", (LEAD, DEV, DEV))
        with self.assertRaises(ValueError):
            Team("project_demo", [LEAD, DEV])
        with self.assertRaises(FrozenInstanceError):
            DEV.role = "orchestrator"

    def test_session_scope(self):
        team = parse(FIXTURE)
        session = Session("project_demo", "agent_dev", "session_one")
        self.assertEqual(team.member_for(session), DEV)
        for changes in (dict(project_id="project_other"), dict(agent_id="agent_unknown")):
            with self.assertRaises(ValueError):
                team.member_for(replace(session, **changes))

    def test_invalid_assignments(self):
        for change in (dict(role="admin"), dict(lifetime="forever"), dict(subagent=1),
                       dict(parent_id=None), dict(parent_id="project_other")):
            with self.assertRaises(ValueError):
                replace(DEV, **change)
        with self.assertRaises(ValueError):
            Team("project_demo", (LEAD, DEV, replace(QA, subagent=False)))

    def test_strict_input(self):
        for data in (dict(version=True), dict(version=2), dict(run=True), dict(members={}),
                     dict(project_id="project_../bad")):
            with self.assertRaises(ValueError):
                parse(json.dumps(dict(json.loads(FIXTURE), **data)))
        with self.assertRaises(ValueError):
            parse(FIXTURE.replace(b'"role":', b'"role":"developer","role":'))
        with self.assertRaises(ValueError):
            parse(FIXTURE.replace(b'"role":', b'"project_id":"project_other","role":'))

    def test_cli_is_redacted_and_plan_only(self):
        command = [sys.executable, "-m", "acc.team"]
        result = subprocess.run(command, input=FIXTURE, capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout)["mode"], "plan-only")
        self.assertNotIn(b"agent_dev", result.stdout)
        self.assertNotIn(b"project_demo", result.stdout)
        failed = subprocess.run(command, input=b"private fixture", capture_output=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertNotIn(b"private fixture", failed.stdout + failed.stderr)
