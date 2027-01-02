# Iteration 076 — Mac card and draft warning

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#125](https://github.com/famloggia/ai-command-center/pull/125)
at 7bc168c78b39dc5058f9d2298faa862662e448ac. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/b22bb251bb0d8e47bce29b31af3c82575dbc1407)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Findings and correction

A test window using the merged views saved a synthetic description, status
and priority and recovered all three after restart. A separate layout probe
found the folder name viewport shrinking from 76 points to zero when the
editor appeared. The [fix and regression test](https://github.com/famloggia/ai-command-center/commit/f5c79f76208cebaa1c73dc9826fc5f127b940e32)
reserve 54 points for the scrollable name. The viewport check failed on the
old layout (exit 15) and passed with the correction. The fix awaits approval.

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

The five focused tests and both Mac checks passed. The last command builds
an isolated test program using the actual views, store and window delegate.
It replaces personal startup with two synthetic names and a fresh private
temporary archive retained locally. Leave the two test windows untouched.
The [driver](../tests/mac_card.swift) enters text, activates both native
menu choices and posts a click inside the test window to save. A second
process verifies all three controls, edits a draft, requests window close
and chooses **Torna alle schede** in the modal warning. The window stays
open, the draft survives and the saved record remains unchanged.
The discard option was not activated. These are automated interactions
at the default window size. A future check could cover smaller windows
and long synthetic names. [Aggregate evidence](evidence/076.json).

## Reconciliation

Read-only sync returned 51 issues, 48 closed and eight milestones.
[Scoped progress](snapshots/076.json) remains 47/48 (97.9%) overall
and 5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal project scan, provider pilot, added
spend, data removal, license change, tag or release.
