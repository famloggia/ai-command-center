# ACC-029 · Delivery evidence

Use the [local dashboard](releases.md) with a reviewed snapshot. In the
issue row expand the delivery summary to inspect the proposal, merge,
checks and deployment history. Links open this repository on GitHub.
Rendering is offline. The dashboard cannot change the board, deploy,
validate a service, roll back software or approve an issue.

A trusted operator may add a delivery object to a snapshot item. This
example records the approved ACC-028 proposal and its tests on main.

```json
{
  "pr": 81,
  "head": "9874521ad95f86e6bcf320c42d105271b90482b2",
  "merge": "9d22187db24fa49275a9af1f713f8c461bce9029",
  "target": "DEV",
  "events": [
    {
      "kind": "check",
      "revision": "9d22187db24fa49275a9af1f713f8c461bce9029",
      "name": "check_release",
      "result": "pass",
      "source": "issues/28"
    }
  ]
}
```

Record one proposal and target per issue per snapshot. Keep previous
snapshots for other revisions or environments. Use null for an unmerged
PR. Supply all required checks in chronological order. Each event needs
a kind, full revision and repository-relative source. Sources may be the
same issue, its comment anchor, an Actions run (actions/runs/ID), a check
(runs/ID) or a pinned report (blob/FULL_SHA/docs/iteration-NNN.md).
No free-form URLs, private logs, credentials or personal details.

- A check names a suite and records pass, fail or pending on the head
  or merge. A retry supersedes only the same suite on the same revision.
  Older results remain visible. Missing main checks and unresolved failures
  or pending results prevent verified credit.
- DEV records local checks only. STAGING and PRODUCTION require a deploy
  event on the merge followed by a validate event with pass or fail.
  Deployment alone provides no validation. The last validation applies.
- A rollback on the deployed merge records restored, the full revision
  restored. It ends the deployment and prevents credit for that delivery.
  Record a later deployment in a new snapshot.

An eligible leaf needs explicit DONE, verified acceptance and a matching
merge revision in addition to the checks above. Evidence can withhold
credit but cannot grant acceptance. Legacy rows without delivery retain
the [existing progress contract](progress.md). The importer is responsible
for checking completeness, ownership, dates, source contents and the
actual relationship between the PR and revisions. The renderer validates
structure and ordering only. Never infer a live deployment from a fixture.

Run `python3 -m unittest discover -s tests -p test_evidence.py` offline.
