# Iteration 036 — Developer count recommendations

2026-12-31 UTC · macOS · Python 3.9.6 · One developer acting as orchestrator

## Approved integration

The owner approved [#84](https://github.com/famloggia/ai-command-center/pull/84)
at 038a0e3. Checked workspace, target, rules, reviews and checks. The
technical identity authored and committed the local merge. The tree on
[published main](https://github.com/famloggia/ai-command-center/commit/8377c2d8c00cf5f1e55432067a786f2d821b2bc0)
matched the approved tree. All 308 tests passed on the proposal, merge
and fetched main. Repeated 12 team checks, confirmed the plan-only preview
and reproduced the 035 dashboard byte for byte. Closed
[ACC-031](https://github.com/famloggia/ai-command-center/issues/31) and
confirmed DONE. The GitHub connector was unavailable. The signed-in UI
provided issue and Project access without new permissions.

## [ACC-032](https://github.com/famloggia/ai-command-center/issues/32) · VERIFY

Dependencies #31, #19 and #21 confirmed DONE. [PR #85](https://github.com/famloggia/ai-command-center/pull/85)
includes the [implementation](https://github.com/famloggia/ai-command-center/commit/f98d9b772e0e8b70d4e68a64dcdbf699835e5bbe)
and [operator guide](sizing.md). The offline comparison keeps the
orchestrator and specialists fixed. It considers dependency waves, task
complexity, exclusive work, risk, per-pair coordination, resource limits
and token ranges. Unknown inputs prevent recommending expansion. If all
choices exceed a known limit, no size is recommended.

- Run `python3 -m acc.sizing < tests/fixtures/sizing.json`. The synthetic
  example selects one developer (14 points). Two would take 11 points but
  exceed the owner limit. Three also exceed CPU, memory and token limits.
  The points are relative estimates. No live throughput or quota was measured.
- `python3 -m unittest discover -s tests -p test_sizing.py` passed 14 cases.
  Repeated all 12 team tests. `python3 -m scripts.check_release` passed
  322 tests. No new privacy findings. Four historical exceptions remain
  tracked under #52.

Local DEV only. No extra agents, paid requests, other project changes,
user data deletion or production deployment. Roll back via reviewed revert.

## Reconciliation

[Kanban](https://github.com/users/famloggia/projects/1) confirmed 31 DONE,
one VERIFY and 18 TODO. Excluding #52 and #77, the [036 snapshot](snapshots/036.json)
shows 31 of 48 accepted (64.5% truncated), 17 remaining and 15 awaiting
prerequisites. Run `python3 -m acc.releases docs/snapshots/036.json dashboard-036.html`
with a new output name. Verified R5 totals, both PR references and the
accepted revision. [R5](https://github.com/famloggia/ai-command-center/milestone/6)
has one of six accepted. Keep #32 open pending owner approval and main
verification. Next consider [ACC-033](https://github.com/famloggia/ai-command-center/issues/33)
after checking #31 and #32. Keep configuration and approval separate from
actual agent activation.
