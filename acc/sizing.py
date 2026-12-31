"""Offline developer-count comparisons. Never schedules or launches work."""
import json
import sys
from graphlib import TopologicalSorter
from heapq import heapreplace

from acc.team import Team, from_dict
from contracts.v1 import require, unique_fields

FIELDS = {"project_id", "tasks", "sizes", "owner_limit", "cpu_slots", "free_mib",
          "worker_mib", "token_budget", "pair_points", "pair_tokens"}


def count(value, minimum=0):
    return type(value) is int and value >= minimum


def stages(tasks):
    """Build conservative dependency waves. Risky or exclusive work runs alone."""
    require(type(tasks) is list and tasks, "tasks required")
    graph = TopologicalSorter()
    index = {}
    for task in tasks:
        require(type(task) is dict and set(task) == {
            "id", "depends", "points", "parallel", "risk", "tokens"}, "invalid task")
        key, deps, tokens = task["id"], task["depends"], task["tokens"]
        require(count(key, 1) and key not in index and count(task["points"], 1), "invalid task id or points")
        require(type(deps) is list and all(count(d, 1) for d in deps)
                and len(set(deps)) == len(deps), "invalid dependencies")
        require(type(task["parallel"]) is bool and task["risk"] in ("normal", "high"), "invalid risk")
        require(tokens is None or (type(tokens) is list and len(tokens) == 2
                and all(count(n) for n in tokens) and tokens[0] <= tokens[1]), "invalid token range")
        graph.add(key, *deps)
        index[key] = task
    require(all(d in index for t in tasks for d in t["depends"]), "unresolved dependency")
    graph.prepare()
    waves = []
    while graph.is_active():
        ready = graph.get_ready()
        serial = 0
        parallel = []
        for key in ready:
            task = index[key]
            if task["parallel"] and task["risk"] == "normal":
                parallel.append(task["points"])
            else:
                serial += task["points"]
        waves.append((serial, sorted(parallel, reverse=True)))
        graph.done(*ready)
    return waves


def duration(waves, size):
    elapsed = 0
    for serial, work in waves:
        loads = [0] * min(size, len(work))
        for points in work:
            heapreplace(loads, loads[0] + points)
        elapsed += serial + max(loads, default=0)
    return elapsed


def recommend(team, data):
    require(isinstance(team, Team) and type(data) is dict and set(data) == FIELDS, "invalid scenario")
    require(data["project_id"] == team.project_id, "project mismatch")
    sizes = data["sizes"]
    require(type(sizes) is list and all(count(n, 1) for n in sizes), "invalid sizes")
    require(count(data["owner_limit"]) and count(data["pair_points"])
            and count(data["pair_tokens"]), "invalid planning limits")
    missing = []
    for field in ("cpu_slots", "free_mib", "worker_mib", "token_budget"):
        if data[field] is None:
            missing.append(field)
        else:
            require(count(data[field], 1 if field == "worker_mib" else 0), "invalid capacity")
    tasks = data["tasks"]
    waves = stages(tasks)
    if any(t["tokens"] is None for t in tasks):
        missing.append("task_tokens")
    base = [sum(t["tokens"][i] for t in tasks if t["tokens"] is not None) for i in (0, 1)]

    current = sum(m.role == "developer" for m in team.members)
    baseline = duration(waves, 1)
    alternatives = []
    for size in sorted({1, 2, current, *sizes}):
        pairs = size * (size - 1) // 2
        coordination = pairs * data["pair_points"]
        cost = duration(waves, size) + coordination
        known = [n + pairs * data["pair_tokens"] for n in base]
        tokens = None if "task_tokens" in missing else known
        required = None if data["worker_mib"] is None else size * data["worker_mib"]
        limits = []
        if size > data["owner_limit"]:
            limits.append("owner_limit")
        if data["cpu_slots"] is not None and size > data["cpu_slots"]:
            limits.append("cpu_slots")
        if required is not None and data["free_mib"] is not None and required > data["free_mib"]:
            limits.append("memory")
        if data["token_budget"] is not None and known[1] > data["token_budget"]:
            limits.append("token_budget")
        if missing and size > 1:
            limits.append("unknown_capacity_or_tokens")
        alternatives.append(dict(developers=size, points=cost, saved_points=baseline-cost,
                                 coordination_points=coordination, tokens=tokens, memory_mib=required,
                                 excluded_by=limits))

    best = min((a for a in alternatives if not a["excluded_by"]),
               key=lambda a: (a["points"], a["developers"]), default=None)
    if best is None:
        reason = "Nessuna opzione rispetta i limiti indicati."
    elif missing:
        reason = "Dati incompleti. Un solo sviluppatore come ipotesi da verificare."
    elif data["owner_limit"] == 1:
        reason = "Il limite del proprietario consente un solo sviluppatore."
    elif best["developers"] == 1:
        reason = "Nessuna alternativa consentita riduce la durata stimata dopo il coordinamento."
    else:
        reason = f"Risparmio stimato di {best['saved_points']} punti dopo il coordinamento."
    return dict(mode="plan-only", current_developers=current,
                recommended_developers=best["developers"] if best else None,
                rationale=reason, missing=missing, provisional=bool(missing),
                uncertainty="Stima per fasi. I punti non misurano il tempo reale. I token non indicano la quota residua.",
                dependency_edges=sum(len(t["depends"]) for t in tasks), waves=len(waves),
                high_risk=sum(t["risk"] == "high" for t in tasks),
                serial_points=sum(s for s, _ in waves),
                peak_parallel_tasks=max(max(1, len(work)) for _, work in waves),
                alternatives=alternatives)


def parse(raw):
    data = json.loads(raw, object_pairs_hook=unique_fields)
    require(type(data) is dict and set(data) == {"team", "work"}, "invalid input")
    return recommend(from_dict(data["team"]), data["work"])


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1, "expected standard input")
        print(json.dumps(parse(sys.stdin.buffer.read()), indent=2, ensure_ascii=False))
    except (ValueError, TypeError, RecursionError, OSError):
        sys.exit("STOP invalid sizing scenario. Check project, tasks, dependencies and limits.")
