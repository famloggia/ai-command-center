# Two-project acceptance pilot

Run from the repository root on a trusted local checkout. Use the already
bound developer session and included usage only. No additional developer,
model request, real project input or external write is needed.

## Rehearse offline

- `python3 -m unittest discover -s tests -p test_pilot.py` substitutes
  marker execution and process metrics. Check the two plans, rejected
  binding, duplicate project, partial log and missing measurement.
- `node --test tests/approvals.test.js` exercises simulated decisions,
  scope, expiry and quotas. These decisions cannot authorize real work.

## Run once with the current developer

Use `python3 -m scripts.check_pilot` with no arguments. The existing
[session controls](sessions.md) must confirm the account, workspace,
exclusive lock and included usage. On STOP, treat delivery as uncertain.
Do not retry automatically. Reconcile any partial work before a fresh run.
Temporary journals disappear on exit. Keep only the aggregate output.

1. Size Aurora's parallel plan and Beacon's serial variant using the same
   planning fixture. Both must recommend one developer. Token ranges and
   resource limits in the fixture are hypothetical.
2. Run separate offline drills for an interrupted sync and lost worker.
   The first discards a partial page. The second permits a single simulated
   retry and ends in manual review.
3. Deliver the fixed Beacon marker then Aurora through the local relay
   under single-use permissions. Verify both histories after reopening,
   including the acknowledgments. Reject a superseded route, a foreign
   cursor and replay. Output lists Aurora first, then Beacon.
4. Sample the pilot process once after delivery. CPU and resident bytes
   describe this process alone. A missing reading stops the check.

## Independent observations

Use `python3 -m acc.github --current --sync` for the real repository
read and `python3 -m scripts.check_alerts` for the existing dated receipt
window. Neither observation attributes tokens to the two markers. Project
columns require a separate check in GitHub.

The [recorded run](evidence/051.json) leaves acceptance false. Keep #47
open until a supported real assignment can be traced through approval,
handoff, logs, measured usage, sync and recovery. Require prior owner
authorization for any additional agents (#90). Match real usage receipts
to the assignment (#77). Never substitute estimates or missing values
for measured consumption. A local pass cannot authorize a release.
