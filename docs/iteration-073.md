# Iteration 073 — Read-only personal project card

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#122](https://github.com/famloggia/ai-command-center/pull/122)
at f6fbd312815f8dd98072b7c2afc3303dcb1e91c6.
The [local technical merge](https://github.com/famloggia/ai-command-center/commit/b356d97e8ca029ccc3a3b232aa46724f31d7d647)
matched that tree. All 621 tests passed before publication and again on
fetched main. Only the four historical #52 exceptions were found.

## Personal view

[Implementation](https://github.com/famloggia/ai-command-center/commit/75602e625dcef3754135638f2adb0ef7a409565f)
uses the original row index from the in-memory list. The [Italian guide](../GUIDA-MAC.md)
covers switching and closing cards. Filtering out a selected name clears
selection permanently until another click. The card displays the literal
folder name and its common parent. No new scan, file access, persistence,
network request or inferred status is needed. The reader is unchanged.

An explicit SwiftUI row tag caused a missing runtime symbol in the Mac
interpreter. Using the list's own stable identifiers fixed startup.

## Reproduction

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui

The [synthetic check](evidence/073.json) needs a Mac desktop. It selects the
second native table row programmatically and checks its name and new row
position after filtering. It checks hiding, clearing the filter, switching,
dismissal and no matches through the model. Five focused reader tests passed.
No manual click or pixel inspection. No personal projects were scanned for
this test. Next, verify clicks and scrolling with synthetic long names.

## Reconciliation

Read-only sync found 51 issues, 48 closed, eight milestones. The
[dashboard input](snapshots/073.json) renders 47/48 accepted (97.9%),
R7 5/6. It restores #47 from acceptance snapshot 067 because 072
misattributed a folder check to #47. Previous records remain unchanged.
[ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No spend, provider pilot, data removal, license
change, tag or release.
