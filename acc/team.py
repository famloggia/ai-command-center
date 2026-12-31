"""Offline role plans. No provisioning, scheduling or execution."""
import json
import sys
from collections import Counter
from dataclasses import dataclass
from typing import Optional, Tuple

from acc.adapter import Session, check_id
from contracts.v1 import require, unique_fields

SPECIALISTS = ("qa", "reviewer", "security", "devops")
ROLES = ("orchestrator", "developer") + SPECIALISTS


@dataclass(frozen=True)
class Member:
    agent_id: str
    role: str
    lifetime: str
    parent_id: Optional[str]
    subagent: bool

    def __post_init__(self):
        check_id(self.agent_id, "agent")
        require(self.role in ROLES, "invalid role")
        require(self.lifetime in ("persistent", "temporary"), "invalid lifetime")
        require(type(self.subagent) is bool, "invalid delegation flag")
        if self.role == "orchestrator":
            require(self.parent_id is None and not self.subagent, "invalid project root")
        else:
            check_id(self.parent_id, "agent")
            require(self.parent_id != self.agent_id, "self reference")

    @property
    def contract_role(self):
        return "specialist" if self.role in SPECIALISTS else self.role


@dataclass(frozen=True)
class Team:
    project_id: str
    members: Tuple[Member, ...]

    def __post_init__(self):
        check_id(self.project_id, "project")
        require(type(self.members) is tuple and all(isinstance(m, Member) for m in self.members),
                "expected immutable roster")
        index = {m.agent_id: m for m in self.members}
        require(len(index) == len(self.members), "duplicate agent")
        roots = [m.agent_id for m in self.members if m.role == "orchestrator"]
        require(len(roots) == 1, "one orchestrator required")
        require(any(m.role == "developer" for m in self.members), "developer required")
        root = roots[0]
        connected = {root}
        for member in self.members:
            if member.agent_id != root and not member.subagent:
                require(member.parent_id == root, "direct member must report to orchestrator")
            path = set()
            key = member.agent_id
            while key not in connected:
                require(key in index and key not in path, "missing or cyclic parent")
                path.add(key)
                key = index[key].parent_id
            connected.update(path)

    def member_for(self, session):
        """Look up a planned role, without granting permission to run it."""
        require(isinstance(session, Session) and session.project_id == self.project_id,
                "session outside project")
        for member in self.members:
            if member.agent_id == session.agent_id:
                return member
        raise ValueError("unplanned agent")

    def preview(self):
        """Use local slot numbers so no project or agent IDs leave the plan."""
        slots = {m.agent_id: i for i, m in enumerate(self.members, 1)}
        counts = Counter(m.role for m in self.members)
        return dict(mode="plan-only", counts={role: counts[role] for role in ROLES},
                    members=[dict(slot=slots[m.agent_id], role=m.role, lifetime=m.lifetime,
                                  parent=slots.get(m.parent_id), subagent=m.subagent)
                             for m in self.members])


def parse(raw):
    return from_dict(json.loads(raw, object_pairs_hook=unique_fields))


def from_dict(data):
    require(type(data) is dict and set(data) == {"version", "project_id", "members"},
            "unexpected team schema")
    require(type(data["version"]) is int and data["version"] == 1, "unsupported version")
    require(type(data["members"]) is list, "invalid roster")
    members = []
    for row in data["members"]:
        require(type(row) is dict and set(row) == {"agent_id", "role", "lifetime", "parent_id", "subagent"},
                "unexpected member schema")
        members.append(Member(**row))
    return Team(data["project_id"], tuple(members))


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1, "expected standard input")
        print(json.dumps(parse(sys.stdin.buffer.read()).preview()))
    except (ValueError, TypeError, RecursionError, OSError):
        sys.exit("STOP invalid team plan. Check the schema, roles and parent links.")
