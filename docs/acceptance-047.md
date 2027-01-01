# ACC-047 acceptance review · 2027-01-01

**[ACC-047](https://github.com/famloggia/ai-command-center/issues/47) accepted in [067](iteration-067.md).**
The owner accepted sequential DEV operation with separate local recovery drills.
The reviewed main passed verification. No live outage or release is claimed.

## Historical recommendation at iteration 066
The [final technical review](iteration-066.md) recommends owner acceptance
for sequential DEV operation with separate local recovery evidence. The two
subscription handoffs succeeded. No live outage was tested. The decision
remains with the owner and no further exchange is authorized.

## Update at iteration 065

The [065 pilot](iteration-065.md) now connects both sequential handoffs,
provisional sizing, owner confirmation, ordered histories, task receipts
and read-only sync in one run. Each fixed marker used two included turns.
The live run verified histories after reopening. Interruption recovery
remains supported by separate [local drills](iteration-059.md) only.
Review that boundary with the owner before acceptance. No further turn
is authorized. The documentation criterion is covered.

## Historical assessment at iteration 057

The following matrix and options describe the earlier baseline. See
[065 evidence](evidence/065.json) for the subsequent live results.

Baseline [main 3821cd2](https://github.com/famloggia/ai-command-center/commit/3821cd2888d88f3073a337653f00225d0c41c90b).
All six listed dependencies were closed as completed and their accepted
revisions are reachable from this baseline. The [delivery rules](definition-of-done.md)
require evidence and acceptance for the issue itself.

## Criterion 1 · Representative multi-project pilot — partial

| Requirement | Evidence and verified scope | Gap for the pilot |
| --- | --- | --- |
| Multiple projects | [051](evidence/051.json) and [053](iteration-053.md) exercised Aurora and Beacon sequentially with one developer. Separate histories survived reopening. | Both are synthetic channels with fixed markers. No two-project run using the subscription handoff is recorded. |
| Real supported handoffs | [020](iteration-020.md) and [052](iteration-052.md) document a real subscription-backed order, local execution and acknowledgment. | The [automatic launcher](../acc/automatic.py) uses one demo session. [Aurora and Beacon](../scripts/check_sessions.py) use generated messages. Their local command executions cannot prove two real handoffs. |
| Team sizing | [051](evidence/051.json) recommended one developer for both plans, with three and four waves. [053](evidence/053.json) joined those plans to the local drill. | Estimates use a fixture. Record the recommendation and the owner limit for the workloads actually handed off. |
| Logs | [051](iteration-051.md) verified six events per project, separate cursors and replay protection. [056](evidence/056.json) preserved both earlier streams. | No shared run record connects both histories to the live exchange and its approvals. |
| Measured usage | [051](evidence/051.json) sampled runner CPU and memory. [052](evidence/052.json) matched all four provider counters on one receipt. [#77 was accepted](iteration-053.md). | The receipt belongs to a different exchange. The [receipt store](../acc/usage.py) scopes by thread and channel. The published records provide no per-task link to Aurora or Beacon. Missing tokens remain unknown. |
| Approvals | [052](iteration-052.md) had one specific owner authorization. [054](evidence/054.json) separated retirement from permission for fresh work. [043](iteration-043.md) tested approval policies locally. | The developer entered both rehearsal decisions. Capture the actual authorization and its scope for each pilot action. The prior live permission is spent. |
| GitHub sync | [053](iteration-053.md) verified the real repository states before dispatch. [056](iteration-056.md) confirmed the baseline after the read limit reset. | Read-only synchronization is demonstrated. Link that observation to the representative run. The issue does not require automatic writes. |
| Recovery | [053](evidence/053.json) blocked reuse after lost acknowledgment. [054](evidence/054.json) allowed separate new work. [055](evidence/055.json) retained a pending result. [056](evidence/056.json) retained an unknown outcome before result persistence. | These are controlled local faults. Demonstrate isolation and review in the pilot without repeating an uncertain operation. No claim about external side effects. |

## Criterion 2 · Document limitations and evidence — documented

The [pilot guide](pilot.md) covers reproduction and stop conditions. The
matrix above identifies each source, environment boundary and missing link.
The reports include technical revisions and the operator decisions.
The [usage guide](usage.md) explains why incomplete exchanges may have
no receipt. Do not recover telemetry by replaying an operation.

## Decision for the owner

**Recommended — retain the current criterion.** Prepare one traceable
pilot with two disposable projects, sequential handoffs and one developer.
Before live use, implement project-scoped routing and receipt attribution
for the supported relay and verify isolation offline. Record a common run
reference, revision, project and task aliases, sizing, authorization,
ordered logs, receipt coverage, read-only sync and recovery outcome.
Keep raw identifiers and counters private. Use a completed exchange per
project for usage evidence. Keep any interrupted attempt separate and
unconfirmed until reviewed. A single pilot can contain several tasks.

No live turn is authorized here. Seek a separate bounded owner decision
before any new subscription exchange. Stop if included usage is uncertain.
[Independent QA and live team operation](https://github.com/famloggia/ai-command-center/issues/90)
remain separate. Neither concurrency nor a second developer is an explicit
#47 prerequisite. Confirm whether sequential handoffs satisfy the intended
scope before running them.

**Alternative — narrow acceptance to local DEV.** This requires an explicit
owner change to #47 and a separate follow-up for the missing integrated
pilot. Do not close #47 on the strength of the existing component checks.
[Release readiness](https://github.com/famloggia/ai-command-center/issues/48)
still depends on #47 and includes a separate licensing decision.

## Reproduce the evidence comparison offline

Run from the root of a full checkout at the review revision with Python
3.9+ and Git. This checks ancestry, merge trees, file identity and selected
observations. It does not rerun live operations or decide acceptance.
Expect six prerequisite revisions, six merge trees and six evidence files.

```sh
python3 -I - <<'PY'
import json
import subprocess
from pathlib import Path

base = "3821cd2888d88f3073a337653f00225d0c41c90b"
def git(*args):
    return subprocess.check_output(["git", *args])

def read(path):
    raw = git("show", base + ":" + path)
    if raw != Path(path).read_bytes():
        raise ValueError(path)
    return json.loads(raw)

items = {r["id"]: r for r in read("docs/snapshots/056.json")["items"]}
assert items[47]["depends"] == [18, 24, 30, 36, 42, 44]
for number in items[47]["depends"]:
    row = items[number]
    assert row["verified"] and row["state"] == "DONE"
    git("merge-base", "--is-ancestor", row["revision"], base)

runs = {}
for n in range(51, 57):
    merge = base + "~" + str(56 - n)
    git("diff", "--exit-code", merge + "^2", merge)
    path = f"docs/evidence/{n:03}.json"
    runs[n] = read(path)
    assert git("show", merge + ":" + path) == Path(path).read_bytes()

assert runs[51]["verified_events"] == [6, 6]
for n in (51, 53, 54):
    assert [p["developers"] for p in runs[n]["plans"]] == [1, 1]
    assert runs[n]["measured_tokens"] is None
live = runs[52]["exchange"]
git("merge-base", "--is-ancestor", live["revision"], base)
assert live["dated_receipts_after_reload"] == 1 and live["check_alerts"] == "pass"
assert live["matched_fields"] == ["input", "output", "cached_input", "cache_writes"]
assert runs[53]["github"] == "read-only" and runs[53]["replacement_blocked"]
assert runs[54]["review"]["next_task"] == "confirmed"
assert runs[55]["interrupted"] == "result-review-required"
assert runs[56]["recovered_outcome"] == "unknown" and not runs[56]["terminal_recorded"]
for n in (55, 56):
    assert runs[n]["prior_streams_unchanged"] and runs[n]["automatic_retries"] == 0
print("6 prerequisite revisions, 6 merge trees and 6 evidence files checked")
PY
```
