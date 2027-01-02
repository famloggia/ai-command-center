# Iteration 085 — Uneven archives and partial reads on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#134](https://github.com/famloggia/ai-command-center/pull/134)
at d11e3da145d6a75233e1fb09e477f35c24fa146f. The local
[technical merge](https://github.com/famloggia/ai-command-center/commit/557d3ff84034a1150712ed82b2513cf8ebedeb09)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Native checks

[New regression test](https://github.com/famloggia/ai-command-center/commit/cade2353169d5524b04e90a0a9b97e8187ec7906)
and [evidence](evidence/085.json). Each mixed run created six private
synthetic histories with 0, 1, 7, 5000, 126 and 3 valid revisions.

- Malformed JSON at revision 8 excluded the third history at startup.
  The empty card and later projects loaded. Activity had 5130 readable rows.
- Two in-memory drafts changed description, phase, priority, action and date.
  Dashboard filtering continued to use saved values.
- The native Activity controls selected today's planned actions and a search
  term. Page two showed the final 8 of 128 matches.
- A directory at the fifth project's next revision simulated a new read
  failure. Refresh excluded that full history. The remaining 5004 records
  contained two matches from the final project. Search and both menus
  survived the loss of page two.
- Returning preserved dashboard search, phase, priority, reverse order,
  selection and both edits. The affected editor still displayed its draft.
  Every pre-existing fixture file matched its original bytes.

No application change was needed for these cases. The [Italian guide](../GUIDA-MAC.md)
explains partial results. Drafts remain in memory. Relaunch recovery, arbitrary
filesystem faults and missing intermediate files were outside this test.
Next, consider local diagnostics identifying excluded projects and retrying
reads while protecting unsaved work.

## Reproduction on an unlocked Mac away from midnight

    python3 -m scripts.check_mac_scale --mixed
    python3 -m scripts.check_mac_scale
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

All three mixed runs and all three uniform runs with 10,000 revisions passed
without reentrant table warnings. Five focused tests passed. Temporary
synthetic archives were retained. No manual visual confirmation.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/085.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal,
tag or release.
