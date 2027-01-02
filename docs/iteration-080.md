# Iteration 080 — Today on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#129](https://github.com/famloggia/ai-command-center/pull/129)
at c3bc5e3e91b4be2e0e3fe1ae3aa15d23ca00d762. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/3d567b97f3fee646d96b4e2a462fefb9c0fe7669)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions

The [Today view](https://github.com/famloggia/ai-command-center/commit/6681843d86c2d67f8b2d5a011cf41c3147c9d6cc)
uses saved local cards independently of the dashboard filters. Overdue
projects come first, oldest deadline first. Today through day six follows.
Other high-priority projects follow in date order, with undated ones last.
Ties use priority then alphabetical order. Each project appears once.
Completed projects are excluded. An alert identifies unavailable cards
as excluded. The next action is emphasized, with a prompt for blank actions.

The dashboard remains the initial view. Returning restores its search,
filters and ordering. Edits affect urgency after saving. No new storage,
folder access or calendar integration. See the [Italian guide](../GUIDA-MAC.md).

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

Five focused tests passed. Synthetic tests covered urgency order, overlaps,
ties, missing actions, completion, drafts, simulated rollover and empty lists.
Native automation switched from a filtered dashboard to Today, selected
the correct record, checked its action in the editor and returned to the
previous search. The same flow passed in a separate 620 × 660 probe.
[Aggregate evidence](evidence/080.json). No manual visual inspection.
A useful next check is keyboard navigation between the views and editor.

## Reconciliation

Authenticated issue search returned 51 issues with #48, #52 and #90 open.
[Scoped progress](snapshots/080.json) remains 47/48 (97.9%) overall and
5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, provider pilot, added spend,
data removal, license change, tag or release.
