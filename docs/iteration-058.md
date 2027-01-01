# Iteration 058 — Project and task usage attribution

2027-01-01 UTC · macOS arm64 · Python 3.9.6 · One developer acting as orchestrator · DEV

## Integration

The owner approved [PR #107](https://github.com/famloggia/ai-command-center/pull/107)
at b6258c2. Verified the clean checkout, remote, Git integrity and matching
trees before publishing the local [technical merge](https://github.com/famloggia/ai-command-center/commit/ee02492759e4e3caebe7b88e2b91dcb67a35e85b).
All 550 tests passed on merge and fetched main. The 057 dashboard
matched byte for byte. GitHub confirmed the merge.

## [ACC-047](https://github.com/famloggia/ai-command-center/issues/47) · VERIFY

[PR #108](https://github.com/famloggia/ai-command-center/pull/108) adds
[task accounting](usage.md) and
[offline tests](../tests/test_task_usage.py). A trusted route binds a fresh
thread before the first prompt. The writer checks the exact binding, confirmed
marker and scoped acknowledgment within the receipt transaction.

On [64a8338](https://github.com/famloggia/ai-command-center/commit/64a8338819e5be2bcbe976073dee2b51b4e2ded4)
run `python3 -m unittest discover -s tests -p test_task_usage.py -v`.
All eight cases passed. Aurora and Beacon shared a run and task alias but
returned separate counters after reopening. Two tasks on one channel also
remained distinct. Swapped, reused and misdirected receipts failed. A lost
acknowledgment left one result pending while the other route succeeded.
Unknown fields stayed unknown. The privacy fixture found no raw identifiers.

The initial package build stopped on the changed accounting module. Reviewed
the generated lock diff and updated only the acc/usage.py digest. All 14
distribution tests and 38 targeted accounting, retention, automatic and
readback tests passed. `python3 -m scripts.check_release` passed 558 tests,
privacy checks (four historical exceptions under #52) and isolated delivery.

## Limits and next step

The [acceptance review](acceptance-047.md) still requires a representative
pilot. These tests use simulated responses, marker execution and usage.
An interruption can leave a reserved thread without counters. Never replay
work to fill that gap. No backfill, real data removal, provider call,
additional spend or deployment occurred. Roll back via a reviewed revert
preserving the private journal.

Next, rehearse a single offline pilot record joining the route and receipt
checks with sizing, approval scope, ordered logs, sync and recovery.
Use only sanitized coverage in public evidence. Obtain separate owner consent
before live use. No acceptance or criterion change requested.

## Reconciliation

Read-only GitHub sync found 51 issues across eight milestones and 47 closed.
The [board](https://github.com/users/famloggia/projects/1) retains #47 in VERIFY.
The [snapshot](snapshots/058.json) covers the 48 planned tasks. Accepted work
remains 46/48 (95.8%) and R7 remains 4/6 (66.6% truncated). #48 waits for #47.
The connector denied PR creation. Published the PR and updated #47 through
the authenticated GitHub interface without changing permissions.
