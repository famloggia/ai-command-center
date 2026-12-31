# Iteration 017 — Recovery, project permissions and duplicate delivery

2026-12-31 UTC · DEV · One developer acting as orchestrator

## Approved integration

The owner approved [#64](https://github.com/famloggia/ai-command-center/pull/64)
at d1dd820. Checked the target, branch rules, permissions and review status.
The local merge used the technical identity for author and committer.
Its tree matched the approved revision. The release check passed 120 tests
on the proposal, on the local merge and after fetching the published
[main](https://github.com/famloggia/ai-command-center/commit/e401060b5d49da88409b6fc258b6633732369161).
GitHub confirmed the merge. The four approved findings in #52 remain visible.

## Evidence for [#65](https://github.com/famloggia/ai-command-center/pull/65)

macOS, Python 3.9.6 and Codex CLI 0.172.0. At f6f1779:

- [#15 recovery](https://github.com/famloggia/ai-command-center/commit/006a7afc2cce30a44cee2529dff6845d488941ec).
  A disposable child signalled readiness with both locks held. A second
  acquisition failed. After forced child termination both locks could be
  reacquired immediately without deleting the directory. No developer
  process was interrupted. The next launch requires a fresh binding.
- [#14 permissions](https://github.com/famloggia/ai-command-center/commit/f6f1779ae3de7b32974a824ff400979e0b221b36).
  One of 16 competing claims succeeded. Synthetic tests denied changed
  senders, tasks and correlations. Revoking one project left the other
  usable. Revocation during validation prevented dispatch. Revocation
  during execution withheld the result. Duplicate delivery after success
  or a bad receipt could not dispatch again. A new ticket rejected a stale
  order. See [reproduction and limits](automatic.md).
- `python3 -m scripts.check_release` passed 129 tests. No new privacy
  findings. `python3 -m scripts.check_sender` checked the current binding
  without inference. One `python3 -m acc.automatic --demo` run used two
  included subscription turns. Order, marker exit 0 and receipt matched.
  No API key, purchased credits, second developer, deployment or invoice audit.

## Acceptance review

| Criterion | Finding |
| --- | --- |
| #14 authorized project messaging | Partial. Trusted local launcher and synthetic grants only. Independent external authorship and real multi-project routing remain unverified. |
| #14 real round trip | Passed for the automatic subscription pilot. |
| #14 errors and disconnects | Offline checks passed. A missing receipt leaves the outcome uncertain. |
| #15 one attached developer | Verified for cooperating local relays on the same user account and canonical origin. No cross-machine guarantee. |
| #15 lifecycle, identity and exit | Existing developer and marker exit verified. Abrupt lock recovery complements [controlled interruption](iteration-013.md). |
| #15 harmless execution and preservation | Passed with the fixed marker and unchanged checkout. |

The operating system frees locks automatically. Recovery does not restart
the developer or repeat work. The in-memory policy expires at exit. A
fresh ticket cannot establish whether an earlier command already ran.
Next test a minimal local record of uncertain outcomes with synthetic
data and explicit reconciliation before allowing a replacement task.

## Reconciliation

[Board](https://github.com/users/famloggia/projects/1) and R2 checked.
#13 done, #14 and #15 open in VERIFY, #16–18 blocked. R2 remains 1/6.
Overall 13/48 done, 2 in verification, 3 blocked, 31 pending. #52 separate.
No criteria or workflow states changed. Review #65 before local integration.
