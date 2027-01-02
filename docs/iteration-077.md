# Iteration 077 — Personal dashboard on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#126](https://github.com/famloggia/ai-command-center/pull/126)
at befb32450d9a495df80bdedc0f16df170c80051a. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/754e275934263a19045576849b4e8982e97f7528)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions and limitations

The [dashboard](https://github.com/famloggia/ai-command-center/commit/9a7de970317f32a0248b657496cc1ba8ae8a3831)
shows saved status and priority per row. Combine both filters with name
search. Sort by name in either direction, priority starting with high or
status starting with active. Ties follow the original alphabetical list.
Unreadable cards remain distinct from unset fields. Reset restores the full
list and original order. See the [Italian guide](../GUIDA-MAC.md).

Selection uses the original row ID. Drafts remain in memory and do not
affect filtering or order until saved. A hidden selection closes the card.
The dashboard loads matching local cards at startup. Other windows' saves
require reopening. Startup time can grow with the number of saved revisions.
The folder reader, storage format, private archive and demo are unchanged.

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

Five focused tests passed. The synthetic window check covers saved values,
combined search and filters, ties, draft edits, reset, unavailable cards and
empty results. The separate native test saves a card, restarts, operates
the dashboard menus and selects the filtered row. It checks all restored
editor fields and returns from the draft warning. The same flow also passed
in a separate 620 × 660 probe. [Aggregate evidence](evidence/077.json).
No manual visual confirmation. Next, check draft navigation with active
filters and long names using synthetic inputs.

## Reconciliation

Read-only sync returned 51 issues, 48 closed and eight milestones.
[Scoped progress](snapshots/077.json) remains 47/48 (97.9%) overall
and 5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal project scan, provider pilot, added
spend, data removal, license change, tag or release.
