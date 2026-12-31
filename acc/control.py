"""Cooperative controls for one local counter. No provider or process controls."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import asdict, dataclass, replace
from threading import Lock

from acc.adapter import Attempt, Operation, Session, State
from acc.lifecycle import ControlledMock
from acc.scheduler import Queue, fields
from contracts.v1 import require, unique_fields

TARGETS = ("project", "agent")
ACTIONS = ("pause", "resume", "stop", "restart", "step")


@dataclass(frozen=True)
class Request:
    number: int
    target: str
    action: str


@dataclass(frozen=True)
class Status:
    project: str = "running"
    agent: str = "running"
    generation: int = 1
    progress: int = 0

    @property
    def effective(self):
        for state in ("stopped", "paused"):
            if state in (self.project, self.agent):
                return state
        return "running"


@dataclass(frozen=True)
class Receipt:
    request: Request
    status: Status
    result: str


class Counter:
    """One serialized worker. Only explicit steps advance the checkpoint."""

    def __init__(self):
        self.status = Status()
        self._start(1, False)

    def _start(self, generation, paused):
        session = Session("project_demo", "agent_counter", f"session_{generation}")
        self.attempt = Attempt(session, "issue_demo", "task_counter", f"corr_{generation}")
        self.adapter = ControlledMock()
        self.adapter.open(session)
        self.adapter.start(Operation.SIMULATE, self.attempt)
        if paused:
            self.adapter.suspend(self.attempt, True)

    def handle(self, request):
        old = self.status
        action, target = request.action, request.target
        current = getattr(old, target)
        if action == "step":
            if old.effective != "running" or self.adapter.suspended or self.adapter.state != State.RUNNING:
                return Receipt(request, old, "held")
            self.status = replace(old, progress=old.progress + 1)
            return Receipt(request, self.status, "advanced")

        if action == "stop":
            new = replace(old, **{target: "stopped"})
        elif action == "restart" and current == "stopped":
            new = replace(old, **{target: "paused"})
        elif action == "pause" and current == "running":
            new = replace(old, **{target: "paused"})
        elif action == "resume" and current == "paused" and old.effective != "stopped":
            new = replace(old, **{target: "running"})
        else:
            return Receipt(request, old, "refused")

        if new.effective != old.effective:
            if new.effective == "stopped":
                event = self.adapter.cancel(self.attempt)
                require(event.simulated and event.attempt == self.attempt and event.phase == "fail"
                        and self.adapter.state == State.READY, "unconfirmed cancellation")
                self.adapter.close()
            elif old.effective == "stopped":
                new = replace(new, generation=old.generation + 1)
                self._start(new.generation, True)
            else:
                self.adapter.suspend(self.attempt, new.effective == "paused")
        if new.effective == "stopped":
            require(self.adapter.state == State.CLOSED, "unconfirmed stop")
        else:
            require(self.adapter.state == State.RUNNING and
                    self.adapter.suspended == (new.effective == "paused"), "unconfirmed transition")
        self.status = new
        return Receipt(request, new, "confirmed")


class Controls:
    """One local session. Dispatch stays closed until a matching receipt arrives."""

    def __init__(self):
        self._lock = Lock()
        self._worker = Counter()
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._queue = Queue(dict(concurrency=1, cpu=1, mib=1, capacity=1, projects=[1]))
        self._pending = None
        self._number = 0
        self._confirmed = self._worker.status
        self._uncertain = False
        self._closed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        with self._lock:
            self._closed = True
            self._queue.pressure = True
        self._pool.shutdown(wait=True)

    def _view(self, request, result):
        return dict(**asdict(request), result=result, last_confirmed=asdict(self._confirmed),
                    effective="unknown" if self._uncertain else self._confirmed.effective,
                    dispatch_open=not self._queue.pressure)

    def request(self, target, action, *, owner=False):
        require(target in TARGETS and action in ACTIONS, "unsupported request")
        with self._lock:
            require(not self._closed, "closed")
            self._number += 1
            request = Request(self._number, target, action)
            if action in ("resume", "restart") and owner is not True:
                return self._view(request, "approval_required")
            if self._pending:
                previous = self._pending[0]
                if action != "stop" or previous.action == "stop":
                    return self._view(request, "busy")
            if self._uncertain and action != "stop":
                return self._view(request, "unresolved")
            if action == "step":
                admission = self._queue.submit(dict(action="submit", job=request.number,
                                                    project=1, priority=0, cpu=1, mib=1))
                if admission != "queued":
                    return self._view(request, "held")
                require(self._queue.dispatch()[1], "step unavailable")
            self._queue.pressure = True
            self._pending = (request, self._pool.submit(self._worker.handle, request))
            return self._view(request, "requested")

    def _matches(self, request, receipt):
        if not receipt or receipt.status != self._worker.status:
            return False
        state = receipt.status
        if state.effective == "stopped":
            if self._worker.adapter.state != State.CLOSED:
                return False
        elif (self._worker.adapter.state != State.RUNNING or
              self._worker.adapter.suspended != (state.effective == "paused")):
            return False
        if request.action == "step":
            return receipt.result == "advanced" and state == replace(
                self._confirmed, progress=self._confirmed.progress + 1)
        if receipt.result == "refused":
            return request.action != "stop" and state == self._confirmed
        expected = {"pause": "paused", "resume": "running", "stop": "stopped", "restart": "paused"}
        return receipt.result == "confirmed" and getattr(state, request.target) == expected[request.action]

    def collect(self, number, timeout=2):
        require(type(number) is int and number > 0, "invalid request")
        with self._lock:
            require(not self._closed and self._pending and self._pending[0].number == number,
                    "stale request")
            request, future = self._pending
        try:
            receipt = future.result(timeout=timeout)
            require(type(receipt) is Receipt and receipt.request == request and
                    type(receipt.status) is Status, "unmatched acknowledgement")
        except TimeoutError:
            receipt = False if future.done() and future.exception() is not None else None
        except Exception:
            receipt = False
        with self._lock:
            require(not self._closed and self._pending and self._pending[0] == request,
                    "superseded request")
            if receipt is None:
                self._uncertain = True
                return self._view(request, "timeout")
            self._pending = None
            if not self._matches(request, receipt):
                self._uncertain = True
                return self._view(request, "unconfirmed")
            # A stop is serialized behind any already submitted finite step.
            # Only a confirmed response can release that allocation.
            for job in list(self._queue.running):
                self._queue.step(dict(action="finish", job=job, attempt=1))
            self._confirmed = receipt.status
            self._uncertain = False
            self._queue.pressure = self._confirmed.effective != "running"
            return self._view(request, receipt.result)


def run(raw):
    steps = json.loads(raw, object_pairs_hook=unique_fields)
    require(type(steps) is list and steps, "missing steps")
    history = []
    with Controls() as controls:
        for step in steps:
            fields(step, "target action owner")
            require(type(step["owner"]) is bool, "invalid demo decision")
            result = controls.request(**step)
            history.append(result)
            if result["result"] == "requested":
                history.append(controls.collect(result["number"]))
    return dict(mode="local_counter", live_authority=False, history=history)


if __name__ == "__main__":
    try:
        print(json.dumps(run(sys.stdin.buffer.read()), indent=2))
    except (ValueError, KeyError, TypeError, RecursionError, RuntimeError, OverflowError, OSError):
        sys.exit("STOP invalid local control scenario.")
