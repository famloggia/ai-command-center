"""Strict validator for complete, dependency-ordered v1 JSONL exports."""
import json
import re
from datetime import datetime

# Each reference names the kind it must resolve to. All fields are required.
REFERENCES = {
    "project": {},
    "agent": {"project_id": "project"},
    "session": {"project_id": "project", "agent_id": "agent"},
    "issue": {"project_id": "project"},
    "event": {"project_id": "project", "session_id": "session", "issue_id": "issue"},
    "evidence": {"project_id": "project", "issue_id": "issue", "event_id": "event"},
}
EXTRA = {
    "project": set(),
    "agent": {"role"},
    "session": set(),
    "issue": {"number"},
    "event": {"task_id", "correlation_id", "phase"},
    "evidence": {"revision"},
}
COMMON = {"version", "kind", "id", "timestamp"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identifier(value, kind):
    require(re.fullmatch(kind + r"_[a-z0-9]{1,48}", value), "invalid identifier")


def unique_fields(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate field")
    return result


def validate(record, records):
    require(type(record) is dict, "object required")
    require(type(record.get("version")) is int and record["version"] == 1, "unsupported version")
    kind = record.get("kind")
    require(isinstance(kind, str) and kind in REFERENCES, "invalid kind")
    require(record.keys() == COMMON | REFERENCES[kind].keys() | EXTRA[kind], "invalid fields")
    for field, value in record.items():
        if field not in ("version", "number"):
            require(isinstance(value, str), "string required")
    identifier(record["id"], kind)
    stamp = record["timestamp"]
    require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", stamp),
            "UTC seconds required")
    try:
        datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise ValueError("invalid calendar date") from None

    for field, target in REFERENCES[kind].items():
        parent = records.get(record[field])
        require(parent and parent["kind"] == target, "unresolved reference")
        if target != "project":
            require(parent["project_id"] == record["project_id"], "cross-project reference")
        require(parent["timestamp"] <= stamp, "reference to later record")

    if kind == "agent":
        require(record["role"] in ("orchestrator", "developer", "specialist"), "invalid role")
    elif kind == "issue":
        require(type(record["number"]) is int and record["number"] > 0, "invalid issue number")
    elif kind == "event":
        identifier(record["task_id"], "task")
        identifier(record["correlation_id"], "corr")
        require(record["phase"] in ("start", "finish", "fail"), "invalid phase")
    elif kind == "evidence":
        require(re.fullmatch("[0-9a-f]{40}", record["revision"]), "full Git revision required")
        event = records[record["event_id"]]
        require(event["issue_id"] == record["issue_id"] and event["phase"] != "start",
                "evidence requires matching terminal event")


def read_export(lines):
    """Return one record per identity and any unfinished correlations."""
    records, tasks, pending = {}, {}, {}
    issues, seen = set(), set()
    for line_no, line in enumerate(lines, 1):
        try:
            row = json.loads(line, object_pairs_hook=unique_fields)
            validate(row, records)
            key = row["id"]
            if key in records:
                require(row == records[key], "conflicting replay")
                continue
            if row["kind"] == "issue":
                identity = (row["project_id"], row["number"])
                require(identity not in issues, "duplicate issue")
                issues.add(identity)
            if row["kind"] == "event":
                scope = (row["project_id"], row["session_id"], row["issue_id"])
                task = row["task_id"]
                require(tasks.setdefault(task, scope) == scope, "task scope mismatch")
                corr = row["correlation_id"]
                if row["phase"] == "start":
                    require(corr not in seen, "reused correlation")
                    seen.add(corr)
                    pending[corr] = row
                else:
                    start = pending.pop(corr, None)
                    require(start and start["task_id"] == task, "unmatched terminal event")
                    require(start["timestamp"] <= row["timestamp"], "reversed event time")
            records[key] = row
        except ValueError as exc:
            raise ValueError(f"line {line_no}: {exc}") from None
    return records, frozenset(pending)


if __name__ == "__main__":
    import sys
    try:
        records, gaps = read_export(sys.stdin)
    except ValueError as exc:
        sys.exit(str(exc))
    print(f"records={len(records)} unfinished={len(gaps)}")
    sys.exit(1 if gaps or not records else 0)
