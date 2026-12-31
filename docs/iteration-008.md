# Iteration 008 — Project details and local startup

2026-12-31 · One Developer Agent also performing orchestration · DEV only

## Owner acceptance on main

The owner approved [#55](https://github.com/famloggia/ai-command-center/pull/55)
at 3e0e480. The fetched [main revision](https://github.com/famloggia/ai-command-center/commit/694a654a13e7ea561b9161413d4eb62580525b75)
matched the approved tree. All 41 tests passed on main, including portfolio,
progress, migration and recovery checks. See [criterion evidence](iteration-007.md).
The orchestrator closed #8, #10 and #11 as completed and verified DONE
in the Project. This unlocked #9 and #12. No production deployment applies.

## Review candidate

[PR #56](https://github.com/famloggia/ai-command-center/pull/56) includes
two topic branches. Reproduce in a clean full checkout with Python 3.9.6
and SQLite using `python3 -m scripts.check_release`. All 47 tests passed.
No new privacy findings. The three historical exceptions remain under #52.

- [#12 implementation](https://github.com/famloggia/ai-command-center/commit/63ab721bae257b86fafc41f8b86e7ad9774f7ac2)
  passed 44 tests before integration. [Startup](startup.md) covers demo,
  local store validation, loopback and health. Invalid options exit 2 before
  opening storage. Unsafe directory permissions exit 1 without leaking paths.
  The tests check absence of a catalog since macOS can create Library in a
  temporary home. GET /health returned OK. An invalid Host returned 403.
- [#9 implementation](https://github.com/famloggia/ai-command-center/commit/33acc49fd613f2f688b045fe304f9edac6889666)
  added three tests for isolation, input validation and missing data.
  Run `python3 -m acc.portfolio --demo --port 0` and select Aurora.
  In Chrome at 1399 px, summary and release showed 18/24, backlog R2,
  three Aurora aliases, four sessions, 2250 synthetic tokens and a timeline.
  Return via Portfolio and select Beacon at 390 px. The six sections showed
  R1, 7/14, two Beacon aliases, three sessions, 875 synthetic tokens and
  its own timestamp. Page width matched viewport throughout. Lumen showed
  unavailable backlog. See [snapshot fields](portfolio.md).

## Decisions and reconciliation

Use optional aggregate imports and active aliases until live adapters
are separately authorized. No paid calls, real project imports or production
changes. The read-only local interface shares one catalog across views.
It requires a trusted machine. Storage remains unencrypted. A real startup
check can initialize or migrate storage. Keep a private backup.

The reloaded [Project](https://github.com/users/famloggia/projects/1)
showed 10 DONE, 2 VERIFY (#9 and #12), 37 TODO and zero elsewhere.
Individual milestone issues confirm R0 at 6/6 and R1 at 4/6 (#7, #8,
#10 and #11), or 10/48 scoped overall. #52 is separate. GitHub milestone
summaries reported 2/6 and 0/6 respectively despite completed issue records.
Use the individual records pending resolution. Do not disturb accepted
issues to change counters.

Next, obtain owner review of #56, verify the approved tree and repeat the
checks on main before acceptance. Reconcile all six R1 issues before closing
the milestone. Plan R2 separately with live inference still disabled.
