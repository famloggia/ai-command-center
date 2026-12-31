# Iteration 024 — Included usage and spending controls

2026-12-31 UTC · macOS · Python 3.9.6 · Codex CLI 0.172.0 · One developer

## Approved integration

The owner approved [#71](https://github.com/famloggia/ai-command-center/pull/71)
at 01da832 and conditional acceptance of #19. The orchestrator checked
target, head, branch rules, discussions and workspace integrity. The
local merge used the technical identity for author and committer.
[Published main](https://github.com/famloggia/ai-command-center/commit/ae622e1b8962f2cc1eec9ac605dbd450effe29a1)
matched the approved tree. All 167 tests passed on the proposal, local
merge and fetched main. The eight usage tests also passed separately,
including receipt replay, rebuild and incomplete input coverage.
GitHub confirmed the merge and [#19](https://github.com/famloggia/ai-command-center/issues/19)
closed as completed for local DEV with synthetic usage notifications.

## [#20](https://github.com/famloggia/ai-command-center/issues/20) in [#72](https://github.com/famloggia/ai-command-center/pull/72)

[Implementation](https://github.com/famloggia/ai-command-center/commit/e08ed48d34d2bedf9079d2478b37f296c847a06c)
and [operator guide](costs.md). The previous check treated absent spend
control information as clear. The installed protocol permits an unknown
state. The shared policy now requires explicit clearance, included usage
and consistent eligibility in the Codex bucket when present. Older clients
without the required signal will stop. Paid execution remains disabled.
Any future paid capability needs separate explicit owner authorization.

- python3 -m scripts.check_release passed 178 tests. No new privacy
  findings. The four historical exceptions remain tracked separately in #52.
- python3 -m unittest discover -s tests -p test_costs.py passed 11 tests.
  Fixtures cover denial before thread creation and the next turn, withheld
  results on revocation, ambiguous credits and missing or conflicting limits.
- python3 -m scripts.check_costs and python3 -m acc.current_session passed
  read-only checks. Included usage was confirmed at check time only.
  No new model turns, purchases, invoices or paid APIs were used in testing.
  No exact remaining quota, future reservation or billing verification.
- The GitHub connector failed. The signed-in browser handled issue,
  project and PR updates. Repository-scoped Git access handled publication.

## Reconciliation

[Project](https://github.com/users/famloggia/projects/1) verified after refresh.
19/48 accepted, #20 moved through DOING to VERIFY, 28 scoped TODO plus #52.
R3 has 1/6 accepted. No deployment. Review #72 and repeat the release and
read-only checks on fetched main before acceptance. Stop dispatch before
any reviewed revert. Next check #12 and #16 before #21 and measure local
sampling overhead without collecting unrelated process details.
