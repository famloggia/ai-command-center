# Iteration 083 — Dashboard and Activity at scale

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#132](https://github.com/famloggia/ai-command-center/pull/132)
at e6ce7bd227a1c7c015763084d36840b3325523b7 was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/0b1b888c05fa88d060854ec13e6c9a7108ca02a3)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Native results

[Proposal](https://github.com/famloggia/ai-command-center/commit/881963f96fae48bda1ad85c0cb0d3ccd830306d9)
and [raw timings](evidence/083.json). Three launches against one new private
archive with 100 projects, each alternating 50 plans and 50 completions over
ten local days. Run away from midnight on an unlocked desktop.

| Operation | Median ms | Range ms |
| --- | ---: | ---: |
| Dashboard load and mount | 1246 | 1200–1373 |
| Dashboard filter / reset | 37 / 76 | 33–40 / 75–80 |
| Open Activity | 859 | 848–1003 |
| Jump to last page | 120 | 102–120 |
| Search project across all pages | 226 | 191–246 |
| Today / week | 114 / 115 | 111–128 / 109–122 |
| Return to dashboard | 160 | 141–171 |

The probe measures elapsed time until the expected table size and a visible
row view, polling at about 5 ms. It excludes compilation, fixture generation
and pauses between steps. It checks jumps to the final row, not continuous
frame rate. Results are local observations without a universal speed target.

The original long table triggered AppKit reentrancy warnings on all three
exploratory runs. A delayed probe reproduced them. Opening took a median
1255 ms. The initial probe forced display and the final one allows normal
rendering, so differences are indicative only. Search showed no clear gain.
Compute local calendar boundaries once per filter and render at most 120
rows per page. The final three runs had no such warnings. The page picker
reached page 84 (40 remaining rows), day page 5 and week page 30 (20 each).
Search found 100 rows. Counts and filters span the full archive.
See the [guide](../GUIDA-MAC.md).

## Reproduce

    python3 -m scripts.check_mac_scale
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

The scale runner retains its private temporary fixture. Five focused tests,
calendar checks and all five native card phases passed. No manual visual
confirmation. Opening still reads every revision synchronously. Next, test
background loading with progress feedback and stale result protection.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. [Snapshot](snapshots/083.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
stays open in DECISION. No personal scan, added spend, data removal, tag or release.
