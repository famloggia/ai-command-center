# Iteration 066 — Final technical review of ACC-047

2027-01-01 UTC · macOS arm64 · Python 3.9.6 · DEV · Orchestrator and sole developer

**Recommendation for [#47](https://github.com/famloggia/ai-command-center/issues/47)**
Accept the sequential DEV pilot if the owner agrees that controlled local recovery
is sufficient alongside the two real handoffs. Keep VERIFY until explicit acceptance.
The issue calls for recovery, without specifying a live outage. The local exercises
cover multiple failure points safely and reproducibly. The live path checks persisted
results after reopening. Neither proves recovery after a real provider interruption.
If that distinction matters for acceptance, keep the criterion open and define the
missing scenario separately. No permission for another live attempt is implied.

## Integration

The owner approved [#115](https://github.com/famloggia/ai-command-center/pull/115)
at a550a829753c00107215768ea8cfd2d16b9be03d. The [local technical merge](https://github.com/famloggia/ai-command-center/commit/aa78424e21c54f62a72447c7a6170e32c22fb584)
matched its tree. GitHub confirmed this merge on main. The 065 dashboard
matched byte for byte. All 611 tests passed before publication and again on
fetched main, including privacy checks with only the four known #52 exceptions.
This review used no new pilot, model exchange, device prompt, paid service,
deployment or deletion of real data. Production deployment is inapplicable
to this DEV evidence review. The previous authorization remains spent.

## Criterion 1 · Representative multi-project pilot

| Requirement | Observation | Boundary |
| --- | --- | --- |
| Two projects and real supported handoffs | [065](evidence/065.json) shows Aurora then Beacon, each with a separate subscription conversation, local execution and acknowledgment. | Two fixed synthetic tasks, two included turns each. No parallel delivery or web automation. |
| Team sizing | The [planner](../scripts/check_integrated.py) recommended one developer and one wave for each single task within the approved cap. | Provisional fixture estimates. No evidence of optimal staffing. |
| Logs | Read-only review of the original journal matched six ordered events per channel to two distinct tasks and one common run. | Private identifiers stay local. |
| Measured usage | Two distinct receipts joined to confirmed markers for #47. Each channel had input, output, cached input and cache write measurements. | Public evidence exposes coverage only. No billing estimate. |
| Approvals | The [065 report](iteration-065.md) records the owner limit, fresh native confirmation and spent decision. [063](evidence/063.json) stopped before dispatch. | The standalone diagnostic conferred no pilot permission. |
| GitHub sync | The [launcher](../scripts/live_pilot.py) required read-only state checks before dispatch. Post-run sync succeeded. | Board status is checked separately. |
| Recovery | [059](evidence/059.json) isolated a lost acknowledgment, let Beacon finish and required separate approval for fresh Aurora work. [055](evidence/055.json) and [056](evidence/056.json) preserved uncertain states across restart without replay. | Local faults and synthetic counters. The live pilot experienced no interruption. |

## Criterion 2 · Limitations and evidence

Documented in the matrix, [pilot guide](pilot.md), [review history](acceptance-047.md)
and [aggregate review](evidence/066.json). The same developer reviewed the evidence.
Independent QA and live team operation remain under [#90](https://github.com/famloggia/ai-command-center/issues/90).
This is a technical recommendation only. No acceptance criterion was changed.

## Reconciliation

Checked #18, #24, #30, #36, #42 and #44 closed as completed. Read-only sync
returned 51 issues, 47 closed and eight milestones. The [snapshot](snapshots/066.json)
counts 46/48 accepted in scope (95.8%) and R7 at 4/6 (66.6% truncated).
Keep [#47 in VERIFY](https://github.com/users/famloggia/projects/1).
[Release readiness and licensing](https://github.com/famloggia/ai-command-center/issues/48)
remain open pending #47 and a separate release decision.

## Offline reproduction

Use a full checkout containing this review. Run `python3 -m scripts.check_release`
on clean main at the technical merge above. The focused suites below passed
9, 17, 18 and 8 cases respectively, included in the 611 total.

```sh
for suite in integrated restart preflight task_usage
do
  python3 -m unittest discover -s tests -p "test_${suite}.py" || exit 1
done
```

The following public comparison requires no account. It checks consistency
and provenance of the committed summaries. The private journal inspection
was performed separately in read-only mode. Expected output is six prerequisites,
five evidence records and two confirmed handoffs with recovery local only.

```sh
python3 - <<'PY'
import json, subprocess
from pathlib import Path

base = "aa78424e21c54f62a72447c7a6170e32c22fb584"
def git(*args):
    return subprocess.check_output(["git", *args])

def read(path, offset):
    merge = base + "~" + str(offset)
    git("diff", "--exit-code", merge + "^2", merge)
    raw = git("show", merge + ":" + path)
    assert Path(path).read_bytes() == raw
    return json.loads(raw)

assert __debug__
git("merge-base", "--is-ancestor", base, "HEAD")
items = {r["id"]: r for r in read("docs/snapshots/065.json", 0)["items"]}
assert items[47]["state"] == "VERIFY" and items[47]["depends"] == [18,24,30,36,42,44]
for n in items[47]["depends"]:
    assert items[n]["verified"] and items[n]["state"] == "DONE"
    git("merge-base", "--is-ancestor", items[n]["revision"], base)

a, b, local, stop, live = [read(f"docs/evidence/{n:03}.json", 65-n)
                          for n in (55,56,59,63,65)]
for r in (a, b, local):
    assert r["scope"] == "temporary-local" and r["prior_streams_unchanged"]
    assert r["automatic_retries"] == 0 and r["accepted"] is False
assert all(r["process_restart"] and r["replay_blocked"] and r["replacement_blocked"]
           for r in (a, b))
assert a["interrupted"] == "result-review-required"
assert b["recovered_outcome"] == "unknown" and not b["terminal_recorded"]
assert local["measured_tokens"] is None and local["approval_mode"] == "rehearsal"
assert [(s["project"], s["task"], s["status"], s["fixture_receipt"])
        for s in local["sequence"]] == [
    ("Aurora","first","retired-unconfirmed",False),
    ("Beacon","first","confirmed",True), ("Aurora","fresh","confirmed",True)]
assert stop["exit_code"] == 1 and stop["model_turns_started"] == 0
assert live["revision"] == git("rev-parse", base+"^1").decode().strip()
assert live["scope"] == "subscription-pilot" and live["github"] == "read-only"
assert live["projects"] == ["Aurora","Beacon"] and live["receipt_count"] == 2
assert live["plans"] == [dict(developers=1, waves=1, provisional=True)] * 2
fields = ["inputTokens","outputTokens","cachedInputTokens","cacheWriteInputTokens"]
assert live["coverage"] == [dict(turns=2, events=6, confirmed=True, measured_fields=fields)] * 2
assert live["invocations"] == live["developer_limit"] == 1 and live["turn_limit"] == 4
assert live["retries"] == live["exit_code"] == 0
assert not live["spent_record_before"] and live["spent_record_after"]
assert all(live[k] is False for k in ("paid_fallback","live_fault_injected","accepted"))
print("6 prerequisites, 5 evidence records, 2 confirmed handoffs, recovery local only")
PY
```
