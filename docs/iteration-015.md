# Iteration 015 — Project boundaries and progress accuracy

2026-12-31 UTC · DEV · One developer and orchestrator

## Integration and privacy decision

The owner approved [#62](https://github.com/famloggia/ai-command-center/pull/62)
at 51b21c9. The 104-test release check passed before integration.
The GitHub merge was requested without first verifying its generated
identity. Fetched [main](https://github.com/famloggia/ai-command-center/commit/98b43a7f1cdd79a41068e149a0acf3968a93d8eb)
matched the reviewed tree. Its head privacy check stopped on author and
committer metadata. Publication paused. In a separate clean worktree
`python3 -m unittest discover -s tests` passed all 104 tests on main.
The release check on that revision remains blocked.

The owner accepted retaining the fourth historical metadata finding for
that revision alone. The address remains visible. No history or account
settings changed. [#52 controls](https://github.com/famloggia/ai-command-center/commit/1752e3f77c7edc9ff5acb8d9fe9fa01d60b898a0)
require the exact historical set. Head and index checks remain strict.
Use local technical merges under [delivery rules](../CONTRIBUTING.md).

## [PR #63](https://github.com/famloggia/ai-command-center/pull/63)

- [#15](https://github.com/famloggia/ai-command-center/commit/e60f248c5c5f23bc459f00f91adc6c72b7b7d602)
  A second Python process in a linked temporary worktree was refused while
  the first held the shared Git directory lock and succeeded after release.
  Rejected wrong or multiple origins, nested roots, redirected Git metadata
  and a changed thread. Independent clones and noncooperating clients
  remain outside the lock. No second developer was launched.
- [#14](https://github.com/famloggia/ai-command-center/commit/2265587a218ecc850e34db34a4fb1c6acf01ddac)
  Simulated revocation after dispatch withheld the result. Losing the
  binding during acknowledgement prevented success. Neither case retried.
  Existing tests reject incorrect project, task, action or correlation.
  Independent sender authentication and multi-project routing remain open.
- [#10](https://github.com/famloggia/ai-command-center/commit/09f7606ef122ed125ceeca3f4677e8c79e20f475)
  Reproduced 1/1 from two intended R1 items with one padded label. New
  imports reject ambiguous labels before writing. Legacy observations
  remain intact with unavailable scores or comparisons. A corrected
  snapshot gives 1/2 (50%). See [progress rules](progress.md).

## Reproduction and reconciliation

macOS, Python 3.9.6. Run `python3 -m scripts.check_release` on the proposed
branch. At 1752e3f all 113 tests passed with exactly four historical
metadata findings and clean head and index. `python3 -m acc.current_session`
passed the existing developer and included-usage checks. No new model
turn for the trials, paid API, credit purchase or deployment.

[Board](https://github.com/users/famloggia/projects/1) and R2 checked.
#13 done, #14 and #15 open in VERIFY, #16–18 blocked. R2 remains 1/6.
Overall 13/48 done, 2 in verification, 3 blocked, 31 pending. #52 separate.
Review #63 before integration. Next test independent local clones with
synthetic identities and define the trusted sender boundary before acceptance.
