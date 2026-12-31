"""Versioned offline provider negotiation. No plugin discovery or live dispatch."""
import json
import sys
from dataclasses import dataclass
from typing import Callable, FrozenSet

from acc.adapter import Adapter, Attempt, Event, MockAdapter, Operation, Session, State
from acc.lifecycle import ControlledMock
from acc.team import ROLES, Team, from_dict
from contracts.v1 import require, unique_fields

SIM = Operation.SIMULATE
CANCEL = Operation.CANCEL
OFFLINE = frozenset({SIM, CANCEL})


@dataclass(frozen=True)
class Provider:
    version: int
    roles: FrozenSet[str]
    capabilities: FrozenSet[Operation]
    factory: Callable[[], Adapter]

    def __post_init__(self):
        require(type(self.version) is int and self.version == 1, "unsupported SDK")
        require(type(self.roles) is frozenset and self.roles and self.roles.issubset(ROLES),
                "invalid roles")
        require(type(self.capabilities) is frozenset and SIM in self.capabilities
                and self.capabilities <= OFFLINE, "offline capabilities required")
        require(callable(self.factory), "factory required")


@dataclass(frozen=True)
class Agreement:
    enabled: FrozenSet[Operation]
    missing: FrozenSet[Operation]
    omitted: FrozenSet[Operation]


def negotiate(provider: Provider, required: FrozenSet[Operation], optional=frozenset()):
    """Pure preflight. Even an optional live operation is outside this SDK profile."""
    require(isinstance(provider, Provider) and type(required) is type(optional) is frozenset
            and SIM in required and required.isdisjoint(optional) and (required | optional) <= OFFLINE,
            "invalid capability request")
    offered = provider.capabilities
    missing = required - offered
    enabled = frozenset() if missing else required | (optional & offered)
    return Agreement(enabled, missing, optional - offered)


class DeferredExample(ControlledMock):
    """First poll is pending. The next poll completes unless explicitly cancelled."""

    def start(self, operation, attempt):
        event = super().start(operation, attempt)
        self._pending = True
        return event

    def poll(self, attempt):
        if self.state is State.RUNNING and self._pending:
            require(attempt == self._active, "attempt mismatch")
            self._pending = False
            return None
        return super().poll(attempt)


def _check(client, state, provider):
    caps = client.capabilities
    require(client.state is state and type(caps) is frozenset and caps == provider.capabilities,
            "adapter contract changed")


def _event(event, attempt, phases):
    require(type(event) is Event and event.simulated is True and event.attempt == attempt
            and type(event.phase) is str and event.phase in phases, "unconfirmed event")


def exercise(provider: Provider, team: Team, attempt: Attempt,
             required=frozenset({SIM}), optional=frozenset(), *, cancel=False):
    """Exercise one fresh trusted offline adapter. No fallback or implicit retry."""
    require(isinstance(team, Team) and isinstance(attempt, Attempt), "invalid binding")
    agreement = negotiate(provider, required, optional)
    member = team.member_for(attempt.session)
    require(not member.subagent and member.role in provider.roles, "role unavailable")
    require(type(cancel) is bool and (not cancel or CANCEL in required), "cancellation must be required")
    result = dict(mode="simulation", activation_authorized=False, role=member.role,
                  enabled=sorted(op.value for op in agreement.enabled),
                  missing=sorted(op.value for op in agreement.missing),
                  omitted=sorted(op.value for op in agreement.omitted), polls=0)
    if agreement.missing:
        return dict(result, outcome="unsupported")

    client = provider.factory()
    _check(client, State.NEW, provider)
    try:
        client.open(attempt.session)
        _check(client, State.READY, provider)
        start = client.start(SIM, attempt)
        _event(start, attempt, ("start",))
        _check(client, State.RUNNING, provider)
        if cancel:
            terminal = client.cancel(attempt)
            _event(terminal, attempt, ("fail",))
            outcome = "cancelled"
        else:
            for _ in range(2):
                result["polls"] += 1
                terminal = client.poll(attempt)
                if terminal is not None:
                    break
                _check(client, State.RUNNING, provider)
            _event(terminal, attempt, ("finish", "fail"))
            outcome = terminal.phase
        _check(client, State.READY, provider)
    finally:
        if client.state is State.READY:
            client.close()
    _check(client, State.CLOSED, provider)
    return dict(result, outcome=outcome)


def _operations(values):
    require(type(values) is list and all(type(v) is str for v in values)
            and len(set(values)) == len(values), "invalid operations")
    return frozenset(Operation(v) for v in values)


def demo(raw):
    data = json.loads(raw, object_pairs_hook=unique_fields)
    require(type(data) is dict and set(data) == {"team", "slot", "cases"}, "invalid demo")
    team = from_dict(data["team"])
    slot = data["slot"]
    require(type(slot) is int and 1 <= slot <= len(team.members), "invalid slot")
    require(type(data["cases"]) is list and 1 <= len(data["cases"]) <= 16, "invalid cases")
    roles = frozenset({"developer"})
    builtins = {"basic": Provider(1, roles, frozenset({SIM}), MockAdapter),
                "deferred": Provider(1, roles, OFFLINE, DeferredExample)}
    reports = []
    for index, case in enumerate(data["cases"], 1):
        require(type(case) is dict and set(case) == {"provider", "required", "optional", "cancel"}
                and type(case["provider"]) is str and case["provider"] in builtins, "invalid case")
        name = case["provider"]
        session = Session(team.project_id, team.members[slot - 1].agent_id, f"session_{index}")
        attempt = Attempt(session, "issue_sample", "task_sample", f"corr_{index}")
        report = exercise(builtins[name], team, attempt, _operations(case["required"]),
                          _operations(case["optional"]), cancel=case["cancel"])
        reports.append(dict(provider=name, **report))
    return reports


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1, "stdin only")
        raw = sys.stdin.buffer.read(65537)
        require(len(raw) <= 65536, "oversize input")
        print(json.dumps(demo(raw), indent=2))
    except (ValueError, KeyError, TypeError, RuntimeError, OverflowError, OSError):
        sys.exit("STOP invalid offline plan or unconfirmed adapter response.")
