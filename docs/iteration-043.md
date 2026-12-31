# Iteration 043 — Autonomy and approval queue

2026-12-31 UTC · macOS · Python 3.9.6 · Node 26.13.1 · One developer acting as orchestrator

## Approved integration

The owner approved [PR #92](https://github.com/famloggia/ai-command-center/pull/92)
at 3086997 for local dispatch. Verified repository integrity, remote,
target, merge status and reviews. The technical identity authored and
committed the local merge. [Published main](https://github.com/famloggia/ai-command-center/commit/a2b50c8e9eaebf8456faa6a3b9a36bde399e4a24)
matched the approved tree. All 398 tests passed on proposal, merge and
fetched main. Repeated 19 dispatch tests. The seven-step recovery report
and 042 dashboard matched byte for byte. Closed
[ACC-038](https://github.com/famloggia/ai-command-center/issues/38)
and confirmed DONE. Used signed-in GitHub pages when the connector failed.

## [ACC-039](https://github.com/famloggia/ai-command-center/issues/39) · VERIFY

Confirmed #5, #33 and #38 DONE. [PR #93](https://github.com/famloggia/ai-command-center/pull/93)
contains the [implementation](https://github.com/famloggia/ai-command-center/commit/c33b8a89daf5aa023f1a6ca3dc957f60b2f37bb9)
and [operator guide](approvals.md). The dispatch simulator selects one
eligible assignment. Manual mode asks for confirmation on every permitted
request. Supervised mode allows automatic summary reading. Bounded
autonomy adds drafting when the role permits it. Checks require explicit
confirmation. Risky actions stay blocked with actor and reason displayed.

The demo defaults to three authorizations and 60 seconds from request.
A confirmation applies once to its issue, slot and action. Changing modes
revokes open requests and grants without restoring quota. These are local
demo choices, adjustable at generation time.

- Run `python3 -m acc.approvals --demo approvals.html` with a new filename.
  Chrome verified modes, approval, rejection, expiry, quota and denial of
  spending and deletion. Repeated single use and expiry from the portfolio
  with default settings. The portfolio rejects POST on the demo route.
- `python3 -m scripts.check_release` passed 405 tests including seven
  approval cases. `node --test tests/approvals.test.js tests/team_ui.test.js`
  passed 11 tests including eight approval cases. No new privacy findings.
  Four historical exceptions remain tracked under #52.

Local DEV simulation only. Reload resets the queue. The page cannot
authenticate an owner or enforce permissions on live adapters. No extra
agents, paid requests, user data deletion, other project changes or
production deployment. Roll back via reviewed revert.

## Reconciliation

[Kanban](https://github.com/users/famloggia/projects/1) confirmed 38 DONE,
one VERIFY and 12 TODO. Excluding #52, #77 and #90, the [043 snapshot](snapshots/043.json)
shows 38 of 48 accepted (79.1% truncated), ten remaining and eight
waiting for prerequisites. Rebuild with
`python3 -m acc.releases docs/snapshots/043.json dashboard-043.html`
using a new output name. [R6](https://github.com/famloggia/ai-command-center/milestone/7)
has two of six accepted (33.3% truncated). Keep #39 open until owner
approval and main verification. Check #34, #37 and #39 before
[ACC-040](https://github.com/famloggia/ai-command-center/issues/40).
