"""Offline role and measurement checks. Never grants acceptance or starts agents."""
import json
import sys

from acc.evidence import review, source
from acc.sizing import count, recommend
from acc.team import from_dict
from contracts.v1 import require, unique_fields


def roles(team, issue, sha, records):
    """Assess separation in the supplied roster, without authenticating people."""
    require(type(records) is list, "invalid reviews")
    members = {m.agent_id: m for m in team.members}
    results = {"qa": "missing", "reviewer": "missing"}
    seen = set()
    for record in records:
        require(type(record) is dict and set(record) == {
            "role", "agent_id", "revision", "source", "result"}, "invalid role record")
        role = record["role"]
        require(role in results and results[role] == "missing", "duplicate or unknown role")
        member = members.get(record["agent_id"])
        require(member and member.role == role and not member.subagent, "role mismatch")
        require(record["revision"] == sha, "stale review")
        path = source(issue, record["source"])
        require(path not in seen and path != f"issues/{issue}", "distinct evidence required")
        seen.add(path)
        require(record["result"] in ("pass", "fail", "pending"), "invalid result")
        results[role] = record["result"]
    return results


def compare(units, baseline, sample):
    """Compare equal batches. Durations and cumulative CPU are milliseconds."""
    for row in (baseline, sample):
        require(type(row) is dict and set(row) == {"elapsed_ms", "cpu_ms"}, "invalid metrics")
        require(count(row["elapsed_ms"], 1) and count(row["cpu_ms"]), "invalid duration")
    require(count(units, 1), "invalid batch")
    old, new = baseline["elapsed_ms"], sample["elapsed_ms"]
    return dict(units=units, estimated_per_second=round(1000 * units / old, 3),
                measured_per_second=round(1000 * units / new, 3),
                throughput_change_pct=round(100 * (old - new) / new, 2),
                cpu_delta_ms=sample["cpu_ms"] - baseline["cpu_ms"],
                next_elapsed_ms=max(old, new), next_cpu_ms=max(baseline["cpu_ms"], sample["cpu_ms"]))


def assess(raw):
    data = json.loads(raw, object_pairs_hook=unique_fields)
    require(type(data) is dict and set(data) == {
        "mode", "team", "work", "issue", "delivery", "reviews", "run"}, "invalid assessment")
    require(data["mode"] in ("simulation", "operator_record"), "invalid provenance")
    team = from_dict(data["team"])
    plan = recommend(team, data["work"])
    single = next(a for a in plan["alternatives"] if a["developers"] == 1)
    issue, delivery = data["issue"], data["delivery"]
    require(type(delivery) is dict and delivery.get("target") == "DEV", "local delivery required")
    sha = delivery["merge"] or delivery["head"]
    checks = review(issue, delivery, sha)
    status = roles(team, issue, sha, data["reviews"])
    check_paths = {event["source"] for event in delivery["events"]}
    require(all(r["source"] not in check_paths for r in data["reviews"]), "reused check")
    run = data["run"]
    require(type(run) is dict and set(run) == {"revision", "agent_id", "completed",
            "baseline", "sample", "tokens", "source"}, "invalid run")
    require(run["revision"] == sha and any(m.role == "developer" and m.agent_id == run["agent_id"]
            for m in team.members), "unbound developer run")
    source(issue, run["source"])
    require(all(r["source"] != run["source"] for r in data["reviews"]), "reused run")
    done = run["completed"]
    require(type(done) is list and all(count(i, 1) for i in done)
            and sorted(done) == sorted(t["id"] for t in data["work"]["tasks"]), "different workload")
    metrics = compare(len(done), run["baseline"], run["sample"])
    actual, estimate = run["tokens"], single["tokens"]
    require(actual is None or count(actual), "invalid usage")
    usage = "unknown"
    if actual is not None and estimate is not None:
        usage = "above" if actual > estimate[1] else "below" if actual < estimate[0] else "within"
    budget = data["work"]["token_budget"]
    reasons = list(single["excluded_by"])
    if plan["provisional"]:
        reasons.append("incomplete_estimates")
    if actual is not None and budget is not None and actual > budget:
        reasons.append("observed_over_budget")
    if "fail" in status.values() or any(e["result"] == "fail" for e in delivery["events"]):
        reasons.append("failed_evidence")
    advice = ["single_developer_only"]
    if not all(v == "pass" for v in status.values()):
        advice.append("independent_roles_incomplete")
    if run["sample"]["elapsed_ms"] > run["baseline"]["elapsed_ms"]:
        advice.append("increase_time_allowance")
    if usage == "above":
        advice.append("increase_token_estimate")
    elif usage == "unknown":
        advice.append("verify_usage")
    if not any(e["revision"] == sha and e["result"] == "pass" for e in delivery["events"]):
        advice.append("missing_revision_check")
    return dict(mode=data["mode"], roles=status, checks=checks.checks, advice=advice,
                revision=sha, issue=issue, independent_identity_verified=False,
                next_token_estimate_high=max(estimate[1], actual) if usage != "unknown" else None,
                separate_roles_recorded=all(v == "pass" for v in status.values()),
                metrics=metrics, estimated_tokens=estimate, reported_tokens=actual,
                usage=usage, original_plan=plan["recommended_developers"],
                suggested_developers=None if reasons else 1, blockers=reasons,
                parallel_execution_verified=False, activation_authorized=False)


if __name__ == "__main__":
    try:
        print(json.dumps(assess(sys.stdin.buffer.read()), indent=2, ensure_ascii=False))
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        sys.exit("STOP check the team, delivery, roles and measurement scope.")
