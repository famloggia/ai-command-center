# ACC-022 · Usage dashboard

Run `python3 -m acc.portfolio --demo --port 0` and open **Consumi** from
the printed loopback address. Select a project, then a session. Choose
7, 14 or 30 UTC calendar days including today. Focus or select a bar for
exact counts. Refresh with **Aggiorna**. A dash means no measurements and
a question mark indicates incomplete data. Demo mode generates synthetic
projects, estimates and resources without opening the real journal.

## Local scope

For a trusted local machine follow [startup](startup.md) without --demo.
Only the authorized AI Command Center relay is connected. Other projects
and sessions are excluded. Session selection requires a project. No raw
receipt, thread, account or filesystem identifiers are sent. Keep the
[authenticated loopback port](hardening.md) private. The JSON endpoint requires the
dashboard header, rejects cross-site requests and disables caching.

The optional --dashboard-resources flag enables a fresh portfolio worker
snapshot on each local dashboard request. It is independent of historical
filters. Missing fields show N/D. The separate --resources startup option
still writes only to the terminal. No continuous monitoring or history
of machine readings. See [resource semantics](resources.md).

## How to read the chart

Each new [receipt](usage.md) gains a UTC recording day in token_dates_v1
in the same SQLite transaction. Existing undated rows are counted separately
and excluded from trends even on replay. The lifetime summary retains them.
Stop the server before a reviewed revert. The additive table can remain.

Measured totals add input and output exactly once. Cache reads and writes
are shown separately with coverage and never added to input. If either
required counter is absent for any receipt, the combined total stays
unavailable. The cards show known subtotals and coverage. A measured zero
is valid. Only complete days contribute to the displayed peak. Exact values
travel as decimal strings. The browser uses approximate ratios only for
bar heights. Estimates are separate and demo-only. No extrapolation, cost
conversion or remaining quota estimate.

Run `python3 -m unittest discover -s tests -p test_dashboard.py` and
`python3 -m unittest discover -s tests -p test_console.py` offline to
reproduce aggregation, scope, UTC boundaries, replay and HTTP checks.

See [local alerts](alerts.md) for stale data, worker thresholds and the read-only source comparison.
