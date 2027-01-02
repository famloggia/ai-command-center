# Iteration 084 — Background loading on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#133](https://github.com/famloggia/ai-command-center/pull/133)
at 78dce40cbb53a648d30c71cd390634e7c13434e4. The local
[technical merge](https://github.com/famloggia/ai-command-center/commit/5b99040bef3c4f740f76390a2a17db8658db2461)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions

[Implementation](https://github.com/famloggia/ai-command-center/commit/ed1f709f4e73ff30c7e4255e33fdb22119795262)
moves dashboard, Activity and individual history reads off the main thread.
The dashboard accepts name searches immediately. Editing and totals wait
for the full result. The progress bar counts examined projects including
empty or unavailable archives. A single card uses a spinner. Activity refresh
keeps the previous data visible and labelled. Returning cancels the read.
Each revision checks cancellation and only the current job can publish
on the main queue. No change to archive format or write permissions.
See the [Italian guide](../GUIDA-MAC.md).

## Reproduce on an unlocked Mac away from midnight

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card
    python3 -m scripts.check_mac_scale

Five focused tests, the UI checks and all six card phases passed. A held
worker returned after its replacement had published. Its obsolete result
was ignored. The native scale probe ran three times with 100 synthetic
projects and 10,000 revisions. It observed multiple intermediate values on
the actual progress bar, typed a startup query, interrupted and reopened
Activity and checked that the 20 rows of the final weekly page remained
available during refresh. No reentrant table warning. The synthetic archives
remain in private temporary directories.

| Operation | Median ms | Range ms |
| --- | ---: | ---: |
| Dashboard with startup search | 781 | 581–791 |
| Open Activity | 605 | 591–662 |
| Refresh with existing rows visible | 462 | 440–464 |

[Measurements](evidence/084.json) exclude compilation and fixture generation.
Refresh measures completion with rows present. Dashboard now opens with a
test query, so results are not directly comparable with iteration 083.
No manual visual confirmation. Project count cannot predict remaining time
when archive sizes vary widely. Next, exercise uneven histories and partial
read failures while retaining draft edits and filters.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The regenerated
[dashboard snapshot](snapshots/084.json) retains 47/48 accepted (97.9%),
R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal,
tag or release.
