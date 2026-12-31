"""Deterministic, single-coordinator scheduling rehearsal. Never runs submitted work."""
import json
import sys
from collections import Counter
from dataclasses import dataclass

from acc.sizing import count
from contracts.v1 import require, unique_fields


@dataclass(frozen=True)
class Job:
    number: int
    project: int
    priority: int
    cpu: int
    mib: int
    queued: int
    attempt: int = 1


def fields(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), "unexpected fields")


class Queue:
    def __init__(self, config):
        fields(config, "concurrency cpu mib capacity projects")
        require(all(count(config[k], 1) for k in ("concurrency", "cpu", "mib", "capacity")),
                "invalid limits")
        projects = config["projects"]
        require(type(projects) is list and projects and all(count(n) for n in projects),
                "invalid project limits")
        self.limits = tuple(projects)
        self.limit = config["concurrency"]
        self.cpu, self.mib = config["cpu"], config["mib"]
        self.capacity = config["capacity"]
        self.waiting = {}
        self.running = {}
        self.closed = {}
        self.last = Counter()
        self.turn = 0
        self.pressure = False

    def submit(self, event):
        fields(event, "action job project priority cpu mib")
        n, p, priority = event["job"], event["project"], event["priority"]
        cpu, mib = event["cpu"], event["mib"]
        require(count(n, 1) and count(p, 1) and p <= len(self.limits) and
                count(priority) and priority <= 3 and count(cpu, 1) and count(mib, 1), "invalid job")
        if n in self.waiting or n in self.running or n in self.closed:
            return "duplicate"
        if not self.limits[p - 1] or cpu > self.cpu or mib > self.mib:
            return "ineligible"
        if self.pressure or len(self.waiting) + len(self.running) >= self.capacity:
            return "backpressure"
        self.waiting[n] = Job(n, p, priority, cpu, mib, self.turn)
        return "queued"

    def usage(self):
        return dict(active=len(self.running), cpu=sum(j.cpu for j in self.running.values()),
                    mib=sum(j.mib for j in self.running.values()))

    def dispatch(self):
        if self.pressure:
            return "pressure", []
        started = []
        active = Counter(j.project for j in self.running.values())
        while self.waiting:
            use = self.usage()
            if use["active"] >= self.limit:
                return "concurrency", started
            eligible = [j for j in self.waiting.values() if active[j.project] < self.limits[j.project - 1]]
            if not eligible:
                return "project_limit", started

            def rank(job):
                # Oldest project turn first. Promote waiting work every two starts.
                priority = max(0, job.priority - (self.turn - job.queued) // 2)
                return self.last[job.project], priority, job.queued

            job = min(eligible, key=rank)
            # Reserve the next turn for a large request instead of starving it.
            if use["cpu"] + job.cpu > self.cpu or use["mib"] + job.mib > self.mib:
                return "resources", started
            self.turn += 1
            self.last[job.project] = self.turn
            active[job.project] += 1
            self.running[job.number] = self.waiting.pop(job.number)
            started.append(dict(job=job.number, project=job.project, attempt=job.attempt))
        return "drained", started

    def step(self, event):
        require(type(event) is dict and "action" in event, "invalid event")
        action = event["action"]
        started = []
        if action == "submit":
            result = self.submit(event)
        elif action == "dispatch":
            fields(event, "action")
            result, started = self.dispatch()
        elif action == "pressure":
            fields(event, "action enabled")
            require(type(event["enabled"]) is bool, "invalid pressure")
            self.pressure = event["enabled"]
            result = "paused" if self.pressure else "available"
        elif action in ("finish", "fail"):
            fields(event, "action job attempt")
            n, attempt = event["job"], event["attempt"]
            require(count(n, 1) and count(attempt, 1), "invalid completion")
            job = self.running.get(n)
            if job is None or job.attempt != attempt:
                result = "stale"
            else:
                self.running.pop(n)
                if action == "fail" and attempt == 1:
                    self.waiting[n] = Job(n, job.project, job.priority, job.cpu, job.mib, self.turn, 2)
                    result = "retry_queued"
                else:
                    result = "finished" if action == "finish" else "failed"
                    self.closed[n] = result
        else:
            raise ValueError("unknown event")
        return dict(action=action, job=event.get("job"), result=result, started=started,
                    waiting=len(self.waiting), **self.usage())


def replay(raw):
    data = json.loads(raw, object_pairs_hook=unique_fields)
    fields(data, "limits events")
    require(type(data["events"]) is list, "invalid event log")
    queue = Queue(data["limits"])
    history = [queue.step(event) for event in data["events"]]
    return dict(mode="simulation", activation_authorized=False, limits=data["limits"], history=history,
                waiting=list(queue.waiting), active=list(queue.running), closed=queue.closed,
                peak=max((e["active"] for e in history), default=0))


if __name__ == "__main__":
    try:
        print(json.dumps(replay(sys.stdin.buffer.read()), indent=2))
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        sys.exit("STOP invalid scheduling scenario.")
