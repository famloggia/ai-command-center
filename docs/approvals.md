# ACC-039 · Autonomy and approval rehearsal

Open **Approvazioni demo** from the [local portfolio](portfolio.md)
or generate a self-contained HTML page. Use a fresh filename.

    python3 -m acc.approvals --demo approvals.html
    python3 -m acc.approvals --ttl 120 --limit 4 custom.html < tests/fixtures/dispatch.json

The portfolio always serves synthetic data. A standalone input must
contain a [dispatch plan](dispatch.md) and only the initial dispatch
event. The router selects one eligible assignment. The page carries
only its numeric issue, slot, role and local policy. Use synthetic
numbers and keep custom pages private. Existing files are preserved.

## Policy

The three [team editor](team-ui.md) preferences map to these modes.
The page starts in Manuale. A team draft cannot authorize an action.

| Mode | Automatic simulations | Require owner confirmation |
| --- | --- | --- |
| Manuale | None | All permitted requests |
| Supervisionata | Read summary | Draft and check |
| Autonomia limitata | Read summary and draft | Check |

A developer may simulate all three actions. QA may read and check.
A reviewer may read and draft. Role limits always apply. Publication,
deletion, spending, permission changes, credential export and unknown
operations are blocked. The request card shows requester role, decision
actor, mode, reason and remaining time where applicable.

- A request expires 60 seconds after creation by default. Configure
  1–3600 seconds. Approval does not extend the deadline. The advance
  button moves the simulated clock forward by one validity interval.
- The default quota is three authorizations per page session, configurable
  from 1 to 100. Automatic actions and manual confirmations each consume
  one unit. Expiry and mode changes never refund it. Rejection costs none.
- A confirmation is single-use for its request, issue, slot and action.
  Switching modes invalidates pending and approved requests. Reloading
  resets the session. No record is stored or sent.

## Checks and boundaries

Run the following checks with Python 3.9+ and Node with its test runner.

    python3 -m unittest discover -s tests -p test_approvals.py
    python3 -m unittest discover -s tests -p test_team_ui.py
    node --test tests/approvals.test.js

In the demo, approve the summary and simulate it once. Advance time to
expire the draft. In supervised mode request a summary and a draft.
Only the draft should wait. Switch to bounded autonomy and request a
draft. Verify the quota and the blocked spending reason.

This is a browser simulation with a local clock and a simulated owner.
No browser decision grants real permission. Authentication, persistent
limits, enforcement at live adapters and live audit remain unverified.
