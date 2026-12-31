# Iteration 020 — Local acceptance and event collection

2026-12-31 UTC · DEV · One developer acting as orchestrator

## Integration and owner decisions

The owner approved [#67](https://github.com/famloggia/ai-command-center/pull/67)
at 6aadfd8 and accepted the [local criteria](iteration-019.md) after
verification. Checked rules, permissions and revisions. The local merge
used the technical identity for author and committer. Its tree matched the
approved proposal. The release check passed 140 tests before integration,
before push and on [fetched main](https://github.com/famloggia/ai-command-center/commit/5a66d47d83404a7f35e3ed98612bea5fa72c9c34).

- [#14](https://github.com/famloggia/ai-command-center/issues/14) closed
  as completed. Account binding passed. One automatic trial matched order,
  marker exit 0 and receipt using two included subscription turns.
- [#15](https://github.com/famloggia/ai-command-center/issues/15) closed
  as completed. The current developer binding passed. The fixed command
  probe reported start and exits 0 and 137 after controlled termination.
  No unresolved marker at preflight. Production deployment inapplicable.

Scope remains local. No independent web sender or distributed lock claim.
The owner authorized repository-only persistent Git access. Git publication
was verified separately from temporary administration and Project updates.
No additional developer, paid API, credit purchase or invoice audit.

## [#16](https://github.com/famloggia/ai-command-center/issues/16) in [#68](https://github.com/famloggia/ai-command-center/pull/68)

[Implementation](https://github.com/famloggia/ai-command-center/commit/939617b4d63f69595f1854b5857cb67cb7b37bb4)
on macOS, Python 3.9.6 and Codex CLI 0.172.0. See the [collector guide](collector.md).

- Structured messages, command start, validated output, exit and error
  categories carry UTC observation times and scoped task aliases. Arbitrary
  text is withheld before SQL. No raw conversation capture.
- The release check passed 146 tests. Six collector tests cover reconnect,
  replay, gaps, cursor isolation, privacy and command wiring. No new privacy
  findings. Four historical exceptions remain tracked in #52.
- The disposable integration check used synthetic messages and a real local
  marker. It resumed after three records, observed six events for one task
  and replayed the stream without duplicates. No inference for this check.
  The live subscription trial above tested main before collector integration.

## Reconciliation

[Project](https://github.com/users/famloggia/projects/1) verified. R2 has
3/6 done (#13–15). #16 moved from BLOCKED through DOING to VERIFY.
#17 and #18 remain blocked. Overall 15/48 done, 1 in verification and
31 pending plus 2 blocked. #52 remains separate. No production deployment.
Review #68, verify merged main and accept #16 before opening work on #17.
Keep the journal during rollback. Older clients ignore its additional table.
