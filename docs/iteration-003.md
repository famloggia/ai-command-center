# Iteration 003 — R0 assessment and domain contracts

2026-12-30 · DEV · One operator acting as Orchestrator and Developer Agent.
Technical checks are self-verification. The owner supplied acceptance decisions
for #2 and #4. No other agent, live inference, purchase or deployment.

## Decisions and evidence

- D-001. Owner approved [PR #49](https://github.com/famloggia/ai-command-center/pull/49)
  at 9a0b19d and acceptance of #4 after rechecking main. Local merge ad7acc6
  preserves that tree and uses a non-personal commit address. The web form
  would have exposed a personal address. No account setting was changed.
- D-002. Owner accepted #2 as an assessment. CLI 0.172.0 reported ChatGPT
  login. The read-only probe on 9a0b19d verified four protocol declarations
  and a readable rate window. Exact concurrency, cost coverage and live event
  fidelity remain unknown. Keep ADR-001 provisional and inference disabled.
  Require a supported handoff in #14, lifecycle and cancellation in #15,
  isolation and concurrency checks in #18 and cost controls in #20.
  Confirm included usage before any live test, even before #20 ships.
- D-003. Use temporary authenticated GitHub tooling only for publication.
  The previous CLI session had been revoked. Keep credentials outside Git.
- D-004. Continue with a single developer. #5 depends on acceptance of #3,
  and #6 requires #3, #4 and #5. Do not start the dependent work on test
  results alone.

## ACC-003 verification

[Contract v1](contracts-v1.md) and its executable Python schema at 93e2b18
cover projects, agents, sessions, issues, events and evidence. The format is
a JSONL export. No database or production migration is claimed.

Reproduced on a clean detached checkout with Python 3.9.6 and Git.

| Command | Result |
| --- | --- |
| `python3 -m unittest discover -s tests -v` | 9 tests passed including invalid field types, missing fields, time ordering, scope, correlation, evidence and replay |
| `python3 -m contracts.v1 < tests/fixtures/synthetic.jsonl` | 14 records across two synthetic projects, 0 unfinished |
| `cat tests/fixtures/synthetic.jsonl tests/fixtures/synthetic.jsonl \| python3 -m contracts.v1` | 14 records after replay |
| `head -5 tests/fixtures/synthetic.jsonl \| python3 -m contracts.v1` | 1 unfinished, expected exit 1 |
| `python3 -m contracts.v1 < /dev/null` | Empty export, expected exit 1 |
| `sh scripts/check_delivery.sh` | Passed on the approved revision, local merge and contract revision |

Review the proposed v1 constraints before adoption, especially one repository
per project, second-resolution UTC, dependency order and full Git SHA-1 IDs.
The in-memory validator is for complete exports. It does not authenticate
evidence, resolve remote commits or implement the privacy baseline.

## Reconciliation before publication

The owner-accepted assessment #2 is closed. Follow-ups are recorded in #14,
#15, #18 and #20 without starting them. The Project shows #1 and #2 DONE,
#3 and #4 VERIFY, #5 and #6 BLOCKED, plus 42 TODO outside R0. At this
checkpoint the verified totals are 2/6 and 2/48. Publication requires a
new temporary CLI authorization. Recheck main after merging #49 before
closing #4. Request review of #3 before starting #5.
