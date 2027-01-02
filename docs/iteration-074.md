# Iteration 074 — Personal project card verified on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#123](https://github.com/famloggia/ai-command-center/pull/123)
at 95c59f8a13b9e854bbc740ab6cb5cdc251a267e8.
The [local merge with technical identity](https://github.com/famloggia/ai-command-center/commit/e5df4a07194dd0e18bf3ebf5552bceb47d881f52)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.
The previous dashboard reproduced byte for byte.

## Personal verification

The unchanged personal launcher opened the Mac view. The owner selected one
row, selected another and pressed **Chiudi scheda**. The owner confirmed
both displayed names matched and the card closed.

A separate local diagnostic copy observed the SwiftUI name view on appearance,
change and disappearance. It selected two rows in sequence through the native
table and checked the displayed value and model against the original list
in memory, then cleared selection and checked disappearance. Both synthetic
and names-only runs passed. This checks view state. The owner verified the
actual clicks and visible result in the original window.

Only direct folder names and the metadata needed to filter entries were used.
No project contents were opened. The [aggregate evidence](evidence/074.json)
contains no personal names, paths, screenshots or raw logs. No new application
code, pilot, spending, data removal, license change, tag or release.

## Reproduction and reconciliation

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui

The five focused tests and synthetic native check passed separately. For
the manual check with permission follow the [Italian guide](../GUIDA-MAC.md).
Select two different rows in turn, compare each full name locally with the
selected row and close the card. Confirm that the list remains available.
Record outcomes only. The diagnostic copy was local to this run.

Read-only sync returned 51 issues, 48 closed and eight milestones.
[Scoped progress](snapshots/074.json) remains 47/48 (97.9%) overall and
5/6 (83.3%) in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
stays open in DECISION. Keep the name-only boundary for future navigation
improvements. A useful next check is keyboard navigation with synthetic names.
