# Iteration 078 — Selectable dashboard counts

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#127](https://github.com/famloggia/ai-command-center/pull/127)
at c0a00da5027bbebb43d8398b1cab3857b679fd53. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/d6b4551e1eb8d037317b2604eb8c334ae613c71d)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions

The [summary](https://github.com/famloggia/ai-command-center/commit/3ee250cfdcd229d215bd46c2c15c133c77b52c83)
counts the full snapshot. Total includes unavailable cards. Five status
counts use saved fields, including unset for readable cards without a status.
High priority overlaps the status groups. Editing a draft leaves counts
unchanged until saved. Each button replaces the search and both filters
while preserving sort order. Total returns to all rows. Reset also restores
alphabetical order. See the [Italian guide](../GUIDA-MAC.md).
No change to the reader, archive format or demo.

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

Five focused tests passed. The synthetic model check covers overlapping
groups, empty lists, unreadable cards, filtering, sorting, drafts and saves.
The separate native test clicks all seven buttons and checks the active
filter, matching IDs and row counts. It also checks the editor, menus,
relaunch and draft warning. The same flow passed in a separate 620 × 660
probe. [Aggregate evidence](evidence/078.json). Automated checks used
synthetic data only. Keyboard and VoiceOver navigation remain unverified.

## Reconciliation

The CLI sync hit GitHub's rate limit. Authenticated issue search returned
51 issues, 48 closed, with #48, #52 and #90 open. Only #48 is in the
original scope. [Scoped progress](snapshots/078.json) remains 47/48
(97.9%) overall and 5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, provider pilot, added spend,
data removal, license change, tag or release.
