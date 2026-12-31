# ACC-010 · Verified progress

Call `acc.progress.progress(items, release=None, previous=None)` with a
complete list for one project. Use a release name to restrict the result.
Both snapshots must cover the same project. Never combine unrelated issue
numbers. Snapshot verification is an assertion by the trusted local importer.
A revision string alone cannot prove acceptance.

- Each issue has a unique positive integer id, a release name and an explicit
  boolean eligible flag. A parent references another issue by id. Referenced
  parents are containers even if their children are excluded or in another
  release. Only eligible leaves count. Reject incomplete trees, cycles and
  duplicate identities.
- Divide the count of DONE leaves with verified true and a full lowercase
  Git revision by all eligible leaves. Display one decimal truncated so
  an incomplete scope cannot round up to 100%. Count missing statuses as
  unknown and DONE without verification or evidence as unverified. Both
  remain in the denominator.
- A missing snapshot returns unknown counts. Empty scope returns 0/0 and
  no percentage. Comparing with the prior snapshot gives previous total,
  signed denominator change and added and removed leaf counts. Select the
  same release for both snapshots. Missing history produces unknown changes.

Reproduce with `python3 -m unittest discover -s tests -p test_progress.py -v`.

Release filters and all item labels must be nonempty strings with no
leading or trailing whitespace. Interior spaces are valid. Reject ambiguous
observations before storage, even when a row would be filtered out.
For example, one accepted R1 and one unfinished R1 with a trailing space
must fail validation. Correcting both labels to R1 yields 1/2 (50%).

For existing stored observations the portfolio shows “Release da correggere”
and no percentage for an ambiguous latest sample. An ambiguous previous
sample contributes no comparison. Submit a corrected snapshot with a newer
timestamp. Stored history and unrelated projects remain untouched.
