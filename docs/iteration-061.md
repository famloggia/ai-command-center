# Iteration 061 — Persistent single-use pilot authorization

2027-01-01 UTC · macOS arm64 · Python 3.9.6 · One developer acting as orchestrator · DEV

## Integration

Verified origin, workspace, branch, Git integrity and the approved
[PR #110](https://github.com/famloggia/ai-command-center/pull/110) at f41e1b0.
The local [technical merge](https://github.com/famloggia/ai-command-center/commit/1feb7f8cdb1ba68bbda67b4978f5a579d7460039)
matched that tree. All 581 tests passed before push and on fetched main.
GitHub confirmed the merge. The regenerated 060 dashboard matched byte for byte.

## [ACC-047](https://github.com/famloggia/ai-command-center/issues/47) · VERIFY

[PR #111](https://github.com/famloggia/ai-command-center/pull/111) connects
the [ledger](../scripts/pilot_consent.py) to the rehearsal. After preflight
the caller commits a single conditional update before workspace setup.
A failed preflight leaves the decision unused. A failure after that commit
leaves it spent even when no conversation opened. No retry or reset exists.

[Recorded results](evidence/061.json) at
[68519b9](https://github.com/famloggia/ai-command-center/commit/68519b9f4fe6363ba9377719cf378d230c532672).
Repeat the [seven ledger cases](../tests/test_pilot_consent.py) ten times and
run the [18 preflight cases](../tests/test_preflight.py) from a clean checkout.

    for i in {1..10}; do python3 -m unittest discover -s tests -p test_pilot_consent.py || exit 1; done
    python3 -m unittest discover -s tests -p test_preflight.py

All ten races admitted exactly one of two synchronized local processes.
A fresh process after abrupt exit and a different workspace after success
both failed to reuse the decision. Missing grants, altered scopes, unsafe
permissions and failed writes stopped execution. The tests used disposable
journals only. No live authorization, model turn, additional spend, deployment
or real data deletion occurred. The complete release check
(`python3 -m scripts.check_release`) passed 592 tests, isolated delivery and
privacy checks with only the four historical exceptions in #52.

## Limits and next decision

The [local guarantee](pilot.md#persistent-single-use-rehearsal-decision-iteration-061)
requires the same OS user and intact journal. It does not cover rollback of
the database, other devices or a machine power loss test. The synthetic
decision cannot authenticate an owner. Next, connect a separately approved
operator decision to a distinct live scope. Test that rehearsal grants
cannot enable it. Keep execution disabled until explicit authorization.
Preserve spent records through any reviewed revert.

## Reconciliation

The connector refused PR creation. Used authenticated GitHub pages to publish
and update #47. Read-only sync returned 51 issues and eight milestones with
47 closed. The [board](https://github.com/users/famloggia/projects/1) retains
#47 in VERIFY. The [plan](snapshots/061.json) remains at 46/48 (95.8%).
R7 remains at 4/6 (66.6% truncated) and #48 waits for #47.
