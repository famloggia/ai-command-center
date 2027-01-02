# Iteration 086 — Local diagnostics and selective retry on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#135](https://github.com/famloggia/ai-command-center/pull/135)
at 6b59a9c1d53c2d2240d14d585e77caa365b25a36 was merged locally using the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/fef1c3647186f2145eabf714f0de5cb7d16fc69f)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions and limits

[Implementation](https://github.com/famloggia/ai-command-center/commit/2d112684b57163de9500460a8394775f63f2920c)
shows a local project picker with a short reason on Dashboard, Today and
Activity. Read failures expose no paths, raw errors or file contents.
Riprova reads one archive in the background. Activity reuses the other
histories and sorts the combined results. Aggiorna still reads all projects.
A stale card may remain visible. Saving and quick actions are blocked while
a problem persists. A changed base revision cannot replace an in-memory edit.
See the [Italian guide](../GUIDA-MAC.md). No repair, migration or draft
persistence across app restarts. A missing intermediate revision may still
look like the end of a history.

## Reproduce on an unlocked desktop away from midnight

    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_scale --mixed
    python3 -m scripts.check_mac_scale
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

All three mixed runs passed with six projects of 0–5000 revisions. The
fixture writer appended the missing bytes to its own incomplete synthetic
record. A second invalid entry remained unavailable. The Activity retry
restored seven matching rows in two runs. Dashboard retry recovered the
card in the third. The tests compared every fixture file with expected bytes,
checked two drafts, filters, ordering and selection, and simulated a newer
saved revision. [Aggregate evidence](evidence/086.json).

The three uniform runs with 10,000 revisions, six native card phases,
calendar checks and five focused tests passed.

The first picker used an explicit tag incompatible with the Mac interpreter.
Using the list identity resolved startup. The first retry click missed a
variable-width row. Anchoring the button at the trailing edge fixed the probe.
No manual visual confirmation. Next, exercise detection of missing intermediate
revisions without modifying archives.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/086.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
