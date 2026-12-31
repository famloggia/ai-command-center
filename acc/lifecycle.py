"""Offline agent lifecycle rehearsal. No live adapter selection or execution."""
import json
import sys

from acc.adapter import Attempt, Event, MockAdapter, Operation, Session, State
from acc.team import from_dict
from contracts.v1 import require, unique_fields


class FailedLaunch(MockAdapter):
    """Inject a refusal before the mock accepts an attempt."""

    def start(self, operation, attempt):
        raise RuntimeError("simulated launch failure")


class ControlledMock(MockAdapter):
    """Only this local double can acknowledge cancellation or suspend polling."""

    controls = frozenset({"stop", "pause", "resume", "reassign"})
    suspended = False

    def suspend(self, attempt, paused):
        self._expect(State.RUNNING)
        require(attempt == self._active and self.suspended != paused, "invalid pause")
        self.suspended = paused

    def poll(self, attempt):
        self._expect(State.RUNNING)
        require(attempt == self._active, "attempt mismatch")
        if self.suspended:
            return None
        return super().poll(attempt)

    @property
    def capabilities(self):
        return super().capabilities | {Operation.CANCEL}

    def cancel(self, attempt):
        self._expect(State.RUNNING)
        require(attempt == self._active, "attempt mismatch")
        self.suspended = False
        self._state = State.READY
        return Event(attempt, "fail", simulated=True)


class Slot:
    """Bind a fresh mock session on each launch. Paused work cannot advance."""

    def __init__(self, team, number, basic):
        self.team = team
        self.number = number
        self.profile = MockAdapter if basic else ControlledMock
        self.adapter = self.profile()
        self.controls = set()
        if Operation.SIMULATE in self.adapter.capabilities:
            self.controls.update(("start", "finish"))
        if Operation.CANCEL in self.adapter.capabilities:
            self.controls.update(self.adapter.controls)
        self.state = "idle"
        self.task = None
        self.attempt = None

    def apply(self, action, task, sequence, fail):
        require(action in self.controls, "unsupported control")
        if action == "start":
            member = self.team.members[self.number - 1]
            session = Session(self.team.project_id, member.agent_id, f"session_{sequence}")
            self.team.member_for(session)
            client = FailedLaunch() if fail else self.profile()
            client.open(session)
            self.adapter = client
        elif action == "pause":
            self.adapter.suspend(self.attempt, True)
            self.state = "paused"
            return "paused"
        elif action == "resume":
            self.adapter.suspend(self.attempt, False)
            self.state = "running"
            return "resumed"
        else:
            if action == "finish":
                event = self.adapter.poll(self.attempt)
                require(event.phase == "finish", "finish unconfirmed")
            else:
                event = self.adapter.cancel(self.attempt)
                require(event.phase == "fail", "stop unconfirmed")
            require(event.simulated and event.attempt == self.attempt, "unconfirmed attempt")
            session = self.attempt.session
            self.task = self.attempt = None
            if action != "reassign":
                self.adapter.close()
                self.state = "finished" if action == "finish" else "stopped"
                return self.state

        attempt = Attempt(session, "issue_demo", f"task_{task}", f"corr_{sequence}")
        try:
            event = self.adapter.start(Operation.SIMULATE, attempt)
        except RuntimeError:
            if self.adapter.state != State.READY:
                raise
            self.adapter.close()
            self.state = "failed"
            return "launch_failed"
        require(event == Event(attempt, "start", True), "launch unconfirmed")
        self.task, self.attempt, self.state = task, attempt, "running"
        return "started" if action == "start" else "reassigned"


ACTIVE = {"running", "paused"}


def rehearse(raw):
    data = json.loads(raw, object_pairs_hook=unique_fields)
    require(type(data) is dict and set(data) == {"team", "basic", "steps"}, "invalid rehearsal")
    team = from_dict(data["team"])
    rows = team.preview()["members"]
    numbers = range(1, len(rows) + 1)
    basic = data["basic"]
    require(type(basic) is list and all(type(n) is int and n in numbers for n in basic)
            and len(basic) == len(set(basic)), "invalid profile")
    slots = {n: Slot(team, n, n in basic) for n in numbers}
    require(type(data["steps"]) is list, "invalid steps")
    history = []

    for seq, step in enumerate(data["steps"], 1):
        require(type(step) is dict and {"slot", "action"} <= step.keys(), "invalid step")
        n, action = step["slot"], step["action"]
        require(type(n) is int and n in numbers and type(action) is str and
                action in ("start", "finish", "pause", "resume", "stop", "reassign"), "unknown step")
        fields = {"slot", "action"}
        task = step.get("task")
        if action in ("start", "reassign"):
            fields.add("task")
            require(type(task) is int and 0 < task < 2 ** 53, "invalid task number")
        fail = step.get("fail_launch", False)
        if action == "start" and "fail_launch" in step:
            fields.add("fail_launch")
        require(set(step) == fields and type(fail) is bool, "unexpected fields")
        row, slot = rows[n - 1], slots[n]
        parent = row["parent"]
        before, previous = slot.state, slot.task
        if action not in slot.controls:
            result = "unsupported"
        elif action == "start" and parent and slots[parent].state != "running":
            result = "parent_inactive"
        elif action == "start" and before in ACTIVE:
            result = "already_active"
        elif action != "start" and before not in ACTIVE:
            result = "inactive"
        elif action in ("pause", "finish") and before != "running":
            result = "requires_running"
        elif action in ("resume", "reassign") and before != "paused":
            result = "requires_pause"
        elif any(r["parent"] == n and slots[r["slot"]].state in ACTIVE for r in rows):
            result = "child_active"
        elif task is not None and any(s.task == task for s in slots.values()):
            result = "task_busy"
        else:
            result = slot.apply(action, task, seq, fail)
        history.append(dict(sequence=seq, slot=n, parent=parent, action=action, result=result,
                            before=before, after=slot.state, previous_task=previous,
                            requested_task=task, task=slot.task, session=slot.adapter.state.value))
    for row in rows:
        slot = slots[row["slot"]]
        row.update(controls=sorted(slot.controls), state=slot.state, task=slot.task,
                   session=slot.adapter.state.value)
    return dict(mode="simulation", members=rows, evidence=history,
                cleanup_pending=[n for n, s in slots.items() if s.adapter.state not in (State.NEW, State.CLOSED)])


if __name__ == "__main__":
    try:
        print(json.dumps(rehearse(sys.stdin.buffer.read()), indent=2))
    except (ValueError, KeyError, TypeError, RecursionError, RuntimeError, OverflowError):
        sys.exit("STOP invalid lifecycle rehearsal or unconfirmed transition.")
