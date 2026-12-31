# Iteration 025 — Local worker resources

2026-12-31 UTC · macOS · Python 3.9.6 · One developer acting as orchestrator

## Approved integration

The owner approved [#72](https://github.com/famloggia/ai-command-center/pull/72)
at 7548b8f and conditional acceptance of #20. Checked the head, target,
rules, discussion and workspace. The local merge used the technical identity
for author and committer. [Fetched main](https://github.com/famloggia/ai-command-center/commit/8e42bbff86d0759eff25d7ca4d1988a1550d63b1)
matched the approved tree. All 178 tests passed on the proposal, merge
and fetched main. The 11 policy tests passed again separately.
Both acc.current_session and scripts.check_costs passed read-only checks.
Paid execution was disabled. The checks cannot establish exact remaining
quota or audit charges. GitHub confirmed the merge and [#20](https://github.com/famloggia/ai-command-center/issues/20)
closed as completed for local DEV.

## [#21](https://github.com/famloggia/ai-command-center/issues/21) in [#73](https://github.com/famloggia/ai-command-center/pull/73)

[Implementation](https://github.com/famloggia/ai-command-center/commit/2e3e4b4d26e0868680d47fd9930ad714cfc46e40)
and [reproduction guide](resources.md). The board confirmed #12 and #16 DONE.
Selected an opt-in startup snapshot to avoid background polling. Each
sample covers one worker and the checkout filesystem. No unrelated process
inventory, private readings, paths or command lines published.

- python3 -m scripts.check_release passed 188 tests, including ten new
  tests for scope, denial, timeouts, missing values, exit races, timing
  and startup. No new privacy findings. Four historical exceptions in #52.
- python3 -m acc.portfolio --demo --check --resources returned UTC time,
  CPU, resident memory, active state and disk capacity with no missing fields.
- python3 -m scripts.check_resources on 2e3e4b4 measured 30 idle bridge
  snapshots. Median 2.413 ms, p95 3.767 ms, max 3.900 ms. Two earlier
  runs had medians 2.383 and 2.011 ms. These are elapsed times on one Mac.
  No sustained load test. Each bridge exited and activity returned to zero.
- No new model turns, purchases, paid services or deployment. Public API
  limits and an unavailable connector required browser verification and
  updates. Repository-scoped Git access handled publication.

## Reconciliation and next decision

[Project](https://github.com/users/famloggia/projects/1) refreshed.
20/48 accepted, #21 moved through DOING to VERIFY, 27 scoped TODO plus #52.
R3 has 2/6 accepted. Review #73 and repeat release, startup and overhead
checks on fetched main before acceptance. Omit --resources to disable or
revert via review. #22 depends on #19–21. Plan timestamped history for
time filters and preserve unknown values and cache semantics in charts.
