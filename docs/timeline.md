# ACC-041 · Local orchestration history

Run from the checkout using Python 3.9 or later. This example uses synthetic
data and a fresh, trusted local directory. Keep the directory private and
outside the checkout and cloud storage.

```sh
root=$(mktemp -d)
root=$(cd "$root" && pwd -P)
python3 -m acc.timeline "$root" project_demo new
python3 -m acc.timeline "$root" project_demo append < tests/fixtures/timeline.json
python3 -m acc.timeline "$root" project_demo view
python3 -m acc.timeline "$root" project_demo summary
```

Open `project_demo/view-9.html` under that directory locally. Search for
`APPROV` to see two events. Select `blocked` to see just the wait. Search
covers individual cells, including the full revision. Time is operator-supplied
UTC, with sequence breaking ties. Views are private snapshots. Generate a
new view after appending events. Existing names are never overwritten.

## Recording contract

Use one stream per project. Import reviewed batches with exactly
`project_id` and `events` as in the fixture. Use opaque project identifiers,
positive integer issue numbers and team slots, UTC to the second and a
continuous sequence starting at one. Use the fixed kind/detail pairs in
`acc.timeline.DETAILS`. Revision is a lowercase 40-hex commit reference
or null, mandatory for evidence. Never enter message text or credentials.
For ACC-038 use `acc.timeline.assignment(receipt, seq, utc)` on an assigned
result from dispatch. Supply the timeline sequence and observation time.
Only the issue and slot are taken from the receipt. Other observations,
including owner decisions, are explicit inputs. Nothing polls providers,
grants approval, verifies a commit or changes workflow status.

Retrying a batch with identical events is safe. A gap, changed replay or
invalid event rejects the entire batch. Check the original source before
retrying. The SQLite journal checks sequence continuity and project binding.
It assumes a trusted local owner and cannot prove authenticity or detect
coordinated edits. Keep the project directory at 0700 and files at 0600.
Use a fresh directory for each demo. There is no automatic cleanup.

Only the counts printed by `summary` are candidates for public export.
No individual records, identifiers, times, revisions or outcomes are copied.
Review even counts for sensitive activity and get approval before sharing.
Never upload the database or private view. Follow [privacy guidance](privacy.md).
