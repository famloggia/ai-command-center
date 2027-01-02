# Iteration 082 — Global activity on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#131](https://github.com/famloggia/ai-command-center/pull/131)
at 0a9adc2bd6dd2bcd4232f2a400bea510dff5bfff. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/3a81856ec4d5f1732105194bed7e9aba15a4c250)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions and limits

[Activity](https://github.com/famloggia/ai-command-center/commit/b58309bea8a0e149e0ff4c9a6bf113a560ca0617)
combines saved history across the startup list regardless of dashboard filters.
Search by project or action, combine period and event type, or select either
completion counter. Only explicit completion events count. The seven-day
window includes today and six previous local calendar days. Counters stay
global during filtering. Undated revisions sort last and remain searchable.

The view reads the existing private store on opening or refresh. Old names
of renamed or absent folders cannot be recovered from hashed keys. Unreadable
histories are excluded with a warning. No archive migration or provider.
See the [Italian guide](../GUIDA-MAC.md).

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

Five focused tests passed. Synthetic tests checked multiple projects, date
boundaries across daylight saving, partial and legacy history, search and
counts. Native automation opened Activity, selected both counters, reset
the menus, searched and returned. AppKit initially warned about reentrant
updates when a filter expanded the table. Recreating the table when row
identities change resolved the warning in standard and compact probes.
[Aggregate evidence](evidence/082.json). No manual visual confirmation.
Next, measure refresh time on larger synthetic archives.

## Reconciliation

Authenticated issue search returned 51 issues with #48, #52 and #90 open.
[Scoped progress](snapshots/082.json) remains 47/48 (97.9%) overall and
5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, provider pilot, added spend,
data removal, license change, tag or release.
