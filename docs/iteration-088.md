# Iteration 088 — Responsive Mac saves on large archives

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#137](https://github.com/famloggia/ai-command-center/pull/137)
at 9d84408623cb12af32e5d5ef41fc5dbfa9bfd241 was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/7b057ea13c16ecbe09c1f62d7e768fd9e310921d)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. GitHub confirmed the merge.

## Measurements

Three fresh synthetic archives per build. Each contained two projects with
5,000 revisions each. After opening the native view, the probe submitted a
manual edit followed by quick completion on the same project. It read back
both revisions outside the timed interval. [Raw timings](evidence/088.json).

| Median in ms | Main elapsed | Proposed elapsed | Main longest gap | Proposed longest gap |
|---|---:|---:|---:|---:|
| Manual | 355 | 314 | 370 | 46 |
| Quick completion | 221 | 176 | 239 | 37 |

Elapsed time runs from submission to model completion. A main queue probe
requested every 10 ms measures the longest interval through the first tick
after completion, so the gap can exceed elapsed time. All six baseline
writes blocked every tick. The proposal allowed 13–25 ticks per write.
These are local samples subject to scheduling and cache effects. They do
not measure rendered frames or establish guaranteed latency.

## Decisions and limits

[Implementation](https://github.com/famloggia/ai-command-center/commit/f748dea1dd7007d9ea9c8c7deff4b48ae9847652)
moves validation, exclusive creation and disk synchronization off the main
queue for manual and quick saves. Reads reuse one bounded buffer and decoder
per chain. Every revision is still checked, including ownership, permissions,
file type, size and content. Gaps, conflicts and changed bases still block
writes. No cached shortcut. Runtime still grows with archive entries and
project history. Arbitrary external edits during a write remain a limitation.

Only one write can run per window. Normal close and quit wait for the user
to try again after completion. The test rejected a concurrent request,
retained a later edit and blocked a save with missing revision 5002.
See the [Italian guide](../GUIDA-MAC.md). Next, exercise concurrent windows
and stale drafts during background writes using synthetic archives.

## Reproduce on an unlocked Mac away from midnight

    python3 -m scripts.check_mac_scale --saves
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_scale --mixed
    python3 -m scripts.check_mac_scale
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

For the synchronous baseline, copy the harness into a fresh directory
and substitute the original two calls, omitting async-only assertions.

    work=$(mktemp -d)
    mkdir "$work/scripts" "$work/tests"
    git show 7b057ea13c16ecbe09c1f62d7e768fd9e310921d:scripts/mac_projects.swift > "$work/scripts/mac_projects.swift"
    cp scripts/check_mac_scale.py "$work/scripts/"
    cp tests/mac_archive_controls.swift "$work/tests/"
    awk '
      /let done:/ { skip=1 }
      /func ready\(/ {
        print "    if phase == 0 { book.save(0, name: names[0]) }"
        print "    else { book.quick(.completed, at: 0, name: names[0]) }"
        print "    finished = ms()"
        print "}"
        skip=0
      }
      !skip {
        sub("beats > 0, ", "")
        if (/checkProtection[(][)]/) {
          print "            print(\"PASS saves\")"
          print "            exit(0)"
          getline
          next
        }
        print
      }' tests/mac_saves.swift > "$work/tests/mac_saves.swift"
    python3 "$work/scripts/check_mac_scale.py" --saves

Native UI and card checks, five focused tests, three mixed and three
uniform archive runs passed. They covered relaunch, draft warnings,
quick buttons, filters, partial reads, retry and unchanged fixtures.
The baseline reconstruction matched the original probe byte for byte.
No manual visual confirmation.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/088.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
