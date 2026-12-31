# Delivery conventions

## Start with an issue
Use the [task template](.github/ISSUE_TEMPLATE/task.md). Replace NNN with the next
unused backlog ID, select the milestone and check each prerequisite against
accepted evidence. Record any blocker on the issue and Project before starting.
Keep credentials, private paths, raw telemetry and conversations out of all public fields.

## Isolate changes
Confirm the canonical origin and a clean checkout with `git status -sb`.
Fetch main and branch from its reviewed revision. Use one branch per issue,
named `acc-NNN/short-topic`. A single developer may switch clean branches.
For concurrent work use a separate authorized worktree per branch, never another
project's checkout. For example, from the repository root with a free local path:

    git fetch origin main
    git worktree add -b acc-004/delivery-conventions ../acc-004 origin/main

Review `git worktree list` and the target before editing. Remove only your own
clean worktree after preserving its commits. Never force a push or disable checks.

## Commit and review
Use `type(ACC-NNN): imperative summary` with a `Refs #number` trailer.
Stage explicit paths, inspect `git diff --cached`, run `git diff --cached --check`
and check the author email is safe to publish. Push the topic branch and use
the [PR template](.github/pull_request_template.md) against main. Avoid automatic
issue closure. An independent reviewer or the owner should reproduce the checks
on the proposed revision, inspect scope and privacy, then record approval or
request changes. Recheck after changes. Respect repository protections and
required checks. Record actor, date, revision and decision in the issue.

## Delivery and versions
Local commits, PRs and merges are DEV. For documents, verify the published
revision and record acceptance without claiming a runtime deployment.
For software, record the target, approved artifact, rollback, smoke test and
owner approval separately before reporting verified production. Revert via a
reviewed revert commit if needed. Reconcile the issue, milestone and Project.

R0–R7 identify roadmap scope. Use immutable annotated `vMAJOR.MINOR.PATCH`
tags for approved software releases, incrementing major for incompatible
changes, minor for compatible features and patch for fixes. Use `-rc.N` for
candidates. Link the changelog and verification record to the exact commit.
Iteration reports are versioned in Git and do not create release tags.

## Sample check
From this checkout run `sh scripts/check_delivery.sh` with Git and a POSIX shell.
The check uses a disposable detached worktree and a synthetic local commit,
tests an invalid and a valid change, and leaves the source checkout untouched.

Before publication, follow the [privacy baseline and local checks](docs/privacy.md).

## Merge identity

For owner-approved integrations use a local merge with the non-personal
technical identity for both author and committer. Verify the approved head,
current target, required reviews, checks and branch rules first. Inspect
the resulting commit and run the complete release check before any push.
Use only a normal fast-forward update of the remote target when permitted.
If protection requires a different route, stop for a privacy-safe decision.
GitHub-generated merges can select personal account metadata even when
every topic commit uses a technical identity.
