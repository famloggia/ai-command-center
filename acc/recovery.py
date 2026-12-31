"""Offline recovery policy for a single reserved dispatch slot."""
from acc.adapter import check_id
from acc.evidence import revision
from acc.progress import STATES
from acc.scheduler import fields
from acc.sizing import count
from contracts.v1 import require

TIMEOUT = 30


def validate(event):
    fields(event, "seq action issue slot correlation now heartbeat worker output revision source")
    now, beat, source = event["now"], event["heartbeat"], event["source"]
    worker, output = event["worker"], event["output"]
    require(count(now, 1) and now < 2**53 and (beat is None or count(beat) and beat <= now),
            "invalid clock")
    require(worker in ("present", "lost") and output in ("none", "partial", "complete"),
            "invalid observation")
    require(count(event["issue"], 1) and count(event["slot"], 1), "invalid job")
    check_id(event["correlation"], "corr")
    require(revision(event["revision"]) if output == "complete" else event["revision"] is None,
            "invalid local reference")
    if source is None:
        return
    fields(source, "project_id issue slot correlation read_at state closed outcome revision control")
    state, outcome, ref = source["state"], source["outcome"], source["revision"]
    require(count(source["issue"], 1) and count(source["slot"], 1) and count(source["read_at"])
            and type(source["closed"]) is bool and state in STATES
            and source["control"] in ("running", "paused", "stopped", "unknown")
            and outcome in ("active", "unknown", "partial", "failed_clean", "complete")
            and (ref is None or revision(ref)), "invalid source")
    check_id(source["project_id"], "project")
    check_id(source["correlation"], "corr")


def assess(event, project, job, last_tick, pressure):
    """Compare a validated observation with a separately bound simulated source read."""
    now, beat, source = event["now"], event["heartbeat"], event["source"]
    worker, output = event["worker"], event["output"]
    lost = worker == "lost"
    stale = beat is None or now - beat >= TIMEOUT
    signals = dict(lost=lost, stale_heartbeat=stale, partial=output == "partial" or (source is not None and source["outcome"] == "partial"))

    def verdict(result, reason):
        return dict(result=result, reason=reason, **signals)

    if signals["partial"]:
        return verdict("manual", "partial")
    if now <= last_tick:
        return verdict("manual", "clock")
    if output == "complete" and (source is None or source["read_at"] != now):
        return verdict("manual", "unconfirmed_output")
    if source is None:
        return verdict("hold", "unavailable")
    state, outcome, ref = source["state"], source["outcome"], source["revision"]
    if source["project_id"] != project or any(source[k] != event[k] for k in ("issue", "slot", "correlation")):
        return verdict("manual", "binding")
    if source["read_at"] != now:
        return verdict("manual" if ref or outcome == "complete" else "hold", "refresh")
    if source["closed"] or state not in ("DOING", "VERIFY"):
        return verdict("manual", "workflow")
    if outcome == "complete" and ref:
        if output == "complete" and ref != event["revision"]:
            return verdict("manual", "revision_mismatch")
        return verdict("verify", "revision")
    if ref or output == "complete" or state == "VERIFY" or outcome == "complete":
        return verdict("manual", "conflict")
    if outcome == "unknown":
        return verdict("hold", "unconfirmed")
    if outcome == "active":
        return verdict("hold", "check_worker") if lost or stale else verdict("active", "healthy")
    # Only failed_clean certifies termination and absence of external effects.
    if not lost:
        return verdict("manual", "worker_present")
    if job.attempt >= 2:
        return verdict("manual", "exhausted")
    if pressure or source["control"] != "running":
        return verdict("hold", "admission")
    return verdict("retry", "confirmed_failure")
