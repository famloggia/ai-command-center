# Iteration 026 — Local usage dashboard

2026-12-31 UTC · macOS · Python 3.9.6 · One developer acting as orchestrator

## Approved integration

The owner approved [#73](https://github.com/famloggia/ai-command-center/pull/73)
at 8077eb8 and conditional acceptance of #21. Checked branch rules,
discussion, revision and workspace. Technical author and committer used
for the local merge. [Fetched main](https://github.com/famloggia/ai-command-center/commit/1a505b9f857d996f970d11471bf4d1736b3620ac)
matched the approved tree. All 188 tests passed on the proposal, merge
and fetched main. Ten resource tests and the private portfolio startup
check passed again. The 30 idle bridge samples had median 2.004 ms,
p95 2.619 ms and maximum 2.779 ms. GitHub confirmed the merge and
[#21](https://github.com/famloggia/ai-command-center/issues/21) closed
as completed for local DEV.

## [#22](https://github.com/famloggia/ai-command-center/issues/22) in [#74](https://github.com/famloggia/ai-command-center/pull/74)

[Implementation](https://github.com/famloggia/ai-command-center/commit/ff9003e041a1960ce3965de091cd9c9a5a5fb452)
and [operator guide](dashboard.md). #19–21 accepted. Earlier receipts
lack dates. Preserve lifetime counts, exclude undated records from trends
and date new receipts atomically in UTC. Separate worker opt-in preserves
terminal privacy. No continuous monitoring or external charts service.

- python3 -m scripts.check_release passed 196 tests. Eight new tests
  and expanded HTTP checks cover scope, time boundaries, replay, incomplete
  counters, cache, exact large sums, isolation and resource settings.
  No new privacy findings. Four historical exceptions remain under #52.
- Chrome verified 7/14/30 days, Aurora session filtering, reset on switching
  to Beacon, daily drill-down and separate synthetic estimates. On a
  disposable local journal, two dated receipts showed known input 10
  (1/2), output 10 (2/2), no complete total and one excluded undated row.
  Resource sharing was off. Both test servers stopped.
- Only one real local relay is authorized. Multiple projects and estimates
  used demo fixtures. No live model calls, paid services or deployment.
  The public API rate limit and unavailable connector required browser
  verification and updates. Git used the repository credential.

## Reconciliation

[Project](https://github.com/users/famloggia/projects/1) verified. 21/48
accepted, #22 moved through DOING to VERIFY, 26 scoped TODO plus #52.
[R3](https://github.com/famloggia/ai-command-center/milestone/4) is 3/6.
Review #74 and repeat release and browser checks on fetched main before
acceptance. Stop serving before a reviewed revert. Next verify #16 and #19
for #23. Use disposable fixtures for retention and redacted exports.
Obtain consent before purging or archiving real data.
