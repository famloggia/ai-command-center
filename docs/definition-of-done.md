# ACC-006 · Definition of Done

GitHub issues and milestones define scope. The Project records current status.
Keep the issue open until acceptance. Append the actor, date, revision,
evidence and reason for each decision. Keep earlier decisions available.

| Status | Entry and next action |
| --- | --- |
| TODO | Objective, priority, scope, criteria and dependencies identified. Confirm prerequisite acceptance before starting. |
| DOING | Assign responsibility, isolate the checkout and implement the agreed scope. Move to VERIFY with reproducible evidence. |
| VERIFY | Review the exact revision and reproduce expected and failure cases. Return defects to DOING. Obtain independent or owner acceptance and verify the merged revision. |
| DEPLOYED | For runtime changes only, record approved artifact, target, deployment result and rollback procedure. Verify target health before DONE. |
| DONE | Every criterion has evidence and recorded acceptance. The published revision is verified and the issue, Project and milestone agree. Documentation and DEV-only tooling can proceed from VERIFY with the production step explicitly marked inapplicable. |
| BLOCKED | Record unmet dependency or failed prerequisite, responsible party and unblock condition. Resume at the last justified state after rechecking. |
| DECISION | Identify the decision maker, alternatives and impact. Record the decision and scope before resuming. |

A failed production check calls for the approved rollback and investigation.
Reopen an issue if its evidence becomes invalid. A merge or a passing command
alone cannot authorize closure.

## Technical checks

From the repository root in a clean, full checkout with Git, POSIX shell and
Python 3.9+, run `python3 -m scripts.check_release`. No package install,
network, login or provider turn is needed. Run from a reviewed commit.
The command prints the tested revision. It stops on a dirty checkout or an
incomplete check. Ignored files are outside the tracked snapshot.

1. Scan the index and HEAD. Require zero matches. For reachable history,
   compare both category and exact revisions against the owner decision in
   [#52](https://github.com/famloggia/ai-command-center/issues/52). Additions,
   substitutions or disappearance require review. The standalone
   `python3 scripts/check_privacy.py history` still reports the four approved findings
   and exits 1. Never attach raw matches. See the [limits](privacy.md).
2. Discover all tests and require contracts, adapter, bridge, Codex probe, privacy and release suites.
   Fail on a skipped or failing test. For local diagnostics run
   `python3 -m unittest discover -s tests -v` and sanitize before sharing.
3. Validate two synthetic projects, replay and a deliberately incomplete
   stream. Expect 14 distinct records twice and exit 1 with one unfinished
   operation for the truncated stream. Run the disposable delivery sample.
4. Require the same clean revision at completion. Exit 0 means technical
   checks passed. Any other exit prevents acceptance pending investigation.

## Acceptance and release record

For each criterion link the issue, PR, full commit, environment, commands,
expected and actual results, reviewer, decision and date. List exceptions,
unverified capabilities and residual risk references. After merge fetch main,
compare the approved tree, repeat the checks there and attach sanitized
results. Confirm the issue closure reason and reread the Project status.

Before closing a milestone, count distinct accepted scoped issues once.
Exclude PRs and out-of-scope follow-ups. For R0 require all six issues
#1–#6 DONE, the verified main revision, linked change summary, privacy review
and a recorded release decision. Reconcile remaining risks separately.
For a software release also require a changelog, versioned artifact, approved
target, smoke tests and rollback evidence. Licensing, paid work and production
require explicit owner authorization. R0 technical checks create no tag,
deployment or live adapter session.
