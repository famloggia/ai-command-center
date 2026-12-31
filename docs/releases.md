# ACC-028 · Iteration and release dashboards

Generate the dated Command Center view from the repository root with Python 3.9+.

    python3 -m acc.releases docs/snapshots/032.json dashboard-032.html

Open the new HTML file locally. Choose a fresh output name each time.
No server, script, account, remote assets or write permissions are required.
Only following a link opens GitHub. Expand a section to see the issue timeline,
accepted revision and unresolved prerequisites. Navigation jumps to the plan,
the iteration or any individual release. Board changes remain manual.

## Scope and trust

This is a reviewed snapshot for this repository, independent of network
availability. It is not a live feed. GitHub remains canonical. The 032
snapshot covers the original 48 roadmap issues. Follow-ups #52 and #77
are outside those milestones. The iteration includes #27 accepted on main
and #28 delivered for review. Titles are short Italian descriptions.
Dependencies were checked for all outstanding issues. Completed rows omit
historical dependencies. See the [iteration report](iteration-032.md).

For another observation, create a separate JSON file following the example.
Record a UTC date, positive iteration number, focus issue numbers and
a complete items list using the [progress contract](progress.md).
Use GitHub issue numbers as IDs. Add a plain title and an optional depends
list of prerequisite numbers. An empty list means no prerequisites.
An omitted list on unfinished work means unknown. Verify states against the
Project and acceptance against reviewed evidence before setting verified.
The renderer trusts this local assertion and never infers it from closure.
Keep private inputs and generated reports outside tracked files.

Only eligible leaves count. Each view shows raw counts in all seven
states plus missing status and unverified DONE counts. In progress means
DOING. Remaining includes all leaves without verified completion, including
those in progress. The percentage truncates to one decimal. An empty scope
has no percentage. Dependencies are evaluated across releases. Missing,
excluded and unverified prerequisites remain unresolved. The waiting count
does not change the recorded BLOCKED state. History links lead to the
issue timeline and evidence links point to the exact Git revision.

Run `python3 -m unittest discover -s tests -p test_releases.py` offline.
