# Iteration 068 — Personal use and deferred licensing

2027-01-01 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Owner decision

The owner chose personal use for now and deferred licensing. No license
was added. The repository remains public. No version, tag, artifact upload,
release or deployment is authorized. No new pilot, additional spend or
removal of real data occurred. Keep [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
open in DECISION and [R7](https://github.com/famloggia/ai-command-center/milestone/8)
open. There is no outstanding decision for personal use.

The [067 checklist](release-readiness.md) is complete for review purposes.
The license and publication criteria remain open. If the owner later
proposes distribution, revisit rights and notices, verify the exact package
on the selected target and seek separate approval before tagging or publishing.
The prior Ubuntu check still covers only the older build.

## Integration and offline evidence

The owner approved [#117](https://github.com/famloggia/ai-command-center/pull/117)
at eb0a87ce3586953026dbb23ddad762fcb0b10fa9. The [technical merge](https://github.com/famloggia/ai-command-center/commit/553b950847a06862d7419e04f8421296a5ebb460)
matched the reviewed tree. GitHub confirmed the merge. All 611 tests
passed before publication and again on fetched main. Privacy checks found
no current matches and only the four historical exceptions in #52.
The regenerated 067 dashboard matched the previous bytes.

The [068 evidence](evidence/068.json) records the local archive comparison.
The build matched the retained 067 archive byte for byte. All 43 locked
files, the installer and the lock matched. The name and content checks
found no privacy flags. The archive stayed local and ignored by Git.
No new operating system or provider was tested.

Running the installed launcher directly from the source distribution
directory failed because its sibling contracts package is only present
in the installed layout. The [source check](distribution.md#personal-use-from-source)
passed with synthetic in-memory data. The guide now distinguishes both paths.
No runtime or build code changed.

## Reproduce from a clean checkout

On the reviewed merge run the following from the repository root.
The second command checks the demo without serving or opening a private store.
For the archive use the [067 verification block](iteration-067.md#offline-verification)
with a fresh output directory and compare the digest to the 068 record.

    python3 -m scripts.check_release
    python3 -B -m acc.portfolio --demo --check

Expected results are 611 passing tests and a successful demo check.
To inspect the decision on the review branch, generate the [snapshot](snapshots/068.json)
using a fresh local output name.

    mkdir -p .acc
    python3 -m acc.releases docs/snapshots/068.json .acc/review-068.html

## Reconciliation

Read-only GitHub sync found 51 issues, 48 closed and eight milestones.
The [board](https://github.com/users/famloggia/projects/1) retains #48
in DECISION. Excluding #52, #77 and #90, accepted work remains 47/48
(97.9%) overall and 5/6 (83.3%) in R7. No automatic closure or release.
