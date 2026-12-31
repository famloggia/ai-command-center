# Iteration 037 — Team configuration and approval

2026-12-31 UTC · macOS · Python 3.9.6 · One developer acting as orchestrator

## Approved integration

The owner approved [PR #85](https://github.com/famloggia/ai-command-center/pull/85)
at f8d4b56. Checked the workspace, target, rules and review status.
The technical identity authored and committed the local merge.
[Published main](https://github.com/famloggia/ai-command-center/commit/adf24105e860cbb936b587065f622abfa5553567)
matched the approved tree. All 322 tests passed on the proposal, merge
and fetched main. Repeated 14 sizing and 12 team tests, confirmed the
one-developer recommendation and reproduced dashboard 036 byte for byte.
Closed [ACC-032](https://github.com/famloggia/ai-command-center/issues/32)
after verification and confirmed DONE. Used signed-in GitHub pages for
issue and Project changes when the connector was unavailable.

## [ACC-033](https://github.com/famloggia/ai-command-center/issues/33) · VERIFY

Dependencies #31 and #32 accepted. [PR #86](https://github.com/famloggia/ai-command-center/pull/86)
contains the [implementation](https://github.com/famloggia/ai-command-center/commit/57869e68ecb0a5444dd9998969e2929b0770580f)
and [operator guide](team-ui.md). The portfolio links to a synthetic
demo. Standalone pages also accept validated local scenarios. Users
can compare developer counts, choose roles, lifetimes, a developer
token budget and an autonomy preference. Approval or rejection locks
the draft. Editing invalidates the decision. Reload restores defaults.

- Run `python3 -m scripts.check_release` for 329 tests, including seven
  editor tests. Run `node --test tests/team_ui.test.js` for three more.
- Chrome verified the demo owner limit, temporary QA, read-only autonomy,
  rejection of 4199 tokens and approval at 4200. Verified edit, rejection
  and reset. The privacy scan flagged a token display expression. Rewrote
  it as a conditional without changing scanning rules. Zero new findings.
  Four historical exceptions remain tracked under #52.
- Local DEV only. The editor supports direct roles, one slot per specialist
  and shared developer lifetime. Specialist capacity is separate. The
  decision stays in memory and grants no operational permissions.
  No extra agents, paid requests, data deletion, other project changes
  or production deployment. Roll back via reviewed revert.

## Reconciliation

[Kanban](https://github.com/users/famloggia/projects/1) confirmed 32 DONE,
one VERIFY and 17 TODO. Excluding #52 and #77, the [037 snapshot](snapshots/037.json)
shows 32 of 48 accepted (66.6% truncated), 16 remaining and 14 awaiting
prerequisites. [R5](https://github.com/famloggia/ai-command-center/milestone/6)
has two of six accepted (33.3%). Rebuild with
`python3 -m acc.releases docs/snapshots/037.json dashboard-037.html`
using a new output name. Keep #33 open until owner approval and main
verification. Next check #13, #31 and #33 before planning
[ACC-034](https://github.com/famloggia/ai-command-center/issues/34)
with simulated lifecycle transitions and no real provisioning.
