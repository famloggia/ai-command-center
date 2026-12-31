# Iteration 016 — Independent clones and sender checks

2026-12-31 UTC · DEV · One developer acting as orchestrator

## Approved integration

The owner approved [#63](https://github.com/famloggia/ai-command-center/pull/63)
at ecf0f30. Checked GitHub permissions, current target, rules and reviews.
A local merge used the technical identity for both author and committer.
The reviewed tree matched [main](https://github.com/famloggia/ai-command-center/commit/80a3f2f0f91c1425b817f8de074a10e112fa058e).
The release check passed 113 tests on the proposal, before the normal
push of the merge and again after fetching main. GitHub confirmed the
merge. No additional privacy findings. The four approved historical
findings in #52 remain visible.

## Evidence for [#64](https://github.com/famloggia/ai-command-center/pull/64)

On macOS with Python 3.9.6 and Codex CLI 0.172.0 at 5ea9b9f:

- `python3 -m scripts.check_release` passed 120 tests, including two
  independent temporary clones with different Git directories. A second
  Python process failed to acquire the same project lock, then succeeded
  after release. Distinct synthetic origins could hold separate locks.
  Shared permissions and a symlink in place of the lock were rejected.
  [Lock implementation](https://github.com/famloggia/ai-command-center/commit/98cb6d888efb9815d4a0945555e26d02d53b3d74).
- `python3 -m scripts.check_sender` verified the local provider account and
  developer binding without inference. Synthetic account changes prevented
  a start or withheld the completed answer. Two simulated projects shared
  task and correlation values. Crossed orders failed before dispatch and
  crossed receipts could not confirm delivery. A matching second grant passed.
  [Account checks](https://github.com/famloggia/ai-command-center/commit/5ea9b9f3e9aa5f37b5699c6ee8472ec15d35f529).
- `python3 -m acc.automatic --demo` ran once. Two included subscription
  turns matched the order, marker exit 0 and receipt. No additional
  developer, API key, purchased credits or billing audit. See the
  [operating limits and persistent empty lock directory](automatic.md).

## Acceptance and reconciliation

| Criterion | Assessment |
| --- | --- |
| #14 authorization and correlation | Partial. Trusted local provider account continuity and synthetic project isolation passed. External web authorship and real multi-project routing remain unverified. |
| #14 real round trip | Passed for the automatic subscription pilot. |
| #14 errors and disconnects | Offline denial, disconnect and no-retry checks passed. |
| #15 one attached developer | Passed within cooperating local relays of this version for the same OS user and canonical origin. Other machines, users and unrelated clients remain outside coverage. |
| #15 identity, lifecycle and exit | Current developer metadata and marker exit verified. See [interruption evidence](iteration-013.md) for the separate model lifecycle. |
| #15 harmless execution and preservation | Marker passed. Offline delivery preserved the checkout. No deployment. |

[Board](https://github.com/users/famloggia/projects/1) and R2 checked.
#13 done, #14 and #15 open in VERIFY, #16–18 blocked. R2 remains 1/6.
Overall 13/48 done, 2 in verification, 3 blocked, 31 pending. #52 separate.
No acceptance criteria changed. Review #64 before a local technical merge.
Next test abrupt lock-holder termination and explicit per-project sender
permissions with synthetic identities, including revocation and replay.
