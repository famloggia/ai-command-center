"""Provider-neutral adapter contract and a single-session offline test double."""
from dataclasses import dataclass
from enum import Enum
from typing import FrozenSet, Optional, Protocol

from contracts.v1 import identifier


class Operation(Enum):
    HANDOFF = "handoff"
    EXECUTE = "execute"
    SIMULATE = "simulate"
    CANCEL = "cancel"


class State(Enum):
    NEW = "new"
    READY = "ready"
    RUNNING = "running"
    CLOSED = "closed"


class UnsupportedOperation(NotImplementedError):
    """The provider cannot perform the requested operation."""


def check_id(value, kind):
    if not isinstance(value, str):
        raise ValueError("invalid identifier")
    identifier(value, kind)


@dataclass(frozen=True)
class Session:
    project_id: str
    agent_id: str
    session_id: str

    def __post_init__(self):
        check_id(self.project_id, "project")
        check_id(self.agent_id, "agent")
        check_id(self.session_id, "session")


@dataclass(frozen=True)
class Attempt:
    session: Session
    issue_id: str
    task_id: str
    correlation_id: str

    def __post_init__(self):
        if not isinstance(self.session, Session):
            raise ValueError("invalid session")
        check_id(self.issue_id, "issue")
        check_id(self.task_id, "task")
        check_id(self.correlation_id, "corr")


@dataclass(frozen=True)
class Event:
    attempt: Attempt
    phase: str
    simulated: bool


class Adapter(Protocol):
    @property
    def capabilities(self) -> FrozenSet[Operation]: ...

    @property
    def state(self) -> State: ...

    def open(self, session: Session) -> None: ...
    def start(self, operation: Operation, attempt: Attempt) -> Event: ...
    def poll(self, attempt: Attempt) -> Optional[Event]: ...
    def cancel(self, attempt: Attempt) -> Event: ...
    def close(self) -> None: ...


class MockAdapter:
    """One explicit binding. No payload, provider, process or storage access."""

    def __init__(self, *, fail=False):
        if type(fail) is not bool:
            raise ValueError("expected boolean outcome selector")
        self._fail = fail
        self._state = State.NEW
        self._seen = set()
        self._issues = {}

    @property
    def capabilities(self):
        return frozenset({Operation.SIMULATE})

    @property
    def state(self):
        return self._state

    def _expect(self, state):
        if self.state != state:
            raise RuntimeError("invalid adapter transition")

    def open(self, session):
        self._expect(State.NEW)
        if not isinstance(session, Session):
            raise ValueError("invalid binding")
        self._session = session
        self._state = State.READY

    def start(self, operation, attempt):
        if operation is not Operation.SIMULATE:
            raise UnsupportedOperation("only simulation is available")
        self._expect(State.READY)
        if not isinstance(attempt, Attempt) or attempt.session != self._session:
            raise ValueError("session mismatch")
        if attempt.correlation_id in self._seen:
            raise ValueError("reused correlation")
        if self._issues.get(attempt.task_id, attempt.issue_id) != attempt.issue_id:
            raise ValueError("task scope mismatch")
        self._issues[attempt.task_id] = attempt.issue_id
        self._seen.add(attempt.correlation_id)
        self._active = attempt
        self._state = State.RUNNING
        return Event(attempt, "start", simulated=True)

    def poll(self, attempt):
        self._expect(State.RUNNING)
        if attempt != self._active:
            raise ValueError("attempt mismatch")
        self._state = State.READY
        return Event(attempt, "fail" if self._fail else "finish", simulated=True)

    def cancel(self, attempt):
        raise UnsupportedOperation("cancellation unavailable")

    def close(self):
        self._expect(State.READY)
        self._state = State.CLOSED
