# Iteration 060 — Preparing the subscription pilot

2027-01-01 UTC · macOS arm64 · Python 3.9.6 · One developer acting as orchestrator · DEV

## Approved integration

Verified origin, workspace, branch, Git integrity and the approved
[PR #109](https://github.com/famloggia/ai-command-center/pull/109) at 4d00e55.
The local [technical merge](https://github.com/famloggia/ai-command-center/commit/553ad80cfb55439172feb7ef1f0e77a65f8d506e)
matched its tree. All 567 tests passed before push and on fetched main.
GitHub confirmed the merge. The regenerated 059 dashboard matched byte for byte.

## [ACC-047](https://github.com/famloggia/ai-command-center/issues/47) · VERIFY

[PR #110](https://github.com/famloggia/ai-command-center/pull/110) adds the
[procedure](pilot.md#subscription-pilot-preparation-iteration-060) and
[offline tests](../tests/test_preflight.py). The [read-only result](evidence/060.json)
was recorded at [d534353](https://github.com/famloggia/ai-command-center/commit/d53435309c015c35635c0f5ddb42ded14c6d3cca)
with `python3 -m scripts.check_preflight`. The current developer binding,
included-use flags, clean revision and GitHub baseline passed. No new thread,
model turn, paid fallback, deployment, additional spend or real data deletion.
The check cannot reserve allowance or establish the remaining quota.

Run `python3 -m unittest discover -s tests -p test_preflight.py -v`.
All 14 cases passed. The in-memory transport exercised two sequential projects,
two turns and five eligibility checks per conversation. Credit availability,
revocation, exhaustion, missing permission, changed identity or revision,
failed sync, disconnect, thread reuse and missing receipt detail stopped
the rehearsal. No second project started after an incomplete first exchange.
Eleven spending and twelve subscription tests also passed.
`python3 -m scripts.check_release` passed 581 tests, isolated delivery and
privacy checks with only the four historical exceptions in #52.

## Decision and reconciliation

The CLI has no live option. Offline decisions are fixtures and the duplicate
guard is local to one rehearsal workspace. Next, bind one authorization to
a reviewed revision and scope, and test durable consumption across workspaces,
concurrent starts and restarts. Keep live execution disabled until separately
authorized. The proposed ceiling is four included turns, with no retries.
Real handoffs, measured usage and owner acceptance remain outstanding.

The connector refused PR creation. Used authenticated GitHub pages to publish
and update #47. Read-only sync returned 51 issues and eight milestones with
47 closed. The [board](https://github.com/users/famloggia/projects/1) retains
#47 in VERIFY. The [plan](snapshots/060.json) remains at 46/48 (95.8%).
R7 remains at 4/6 (66.6% truncated) and #48 waits for #47.
