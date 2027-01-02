# Iteration 091 — Mac comparison readability and keyboard access

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#140](https://github.com/famloggia/ai-command-center/pull/140)
at fa3c946cfa506ee6b5dfb7b5f59bf19ea687eb7d was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/092c6ce49b202fd5ac13f15ac37a8a5a8c59e1ff)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Findings and changes

[Implementation](https://github.com/famloggia/ai-command-center/commit/b813dabcb09a211fffd91e77fd41fd512bd33ad8)
uses a 580 × 460 point sheet, primary text for headings and instructions,
explicit empty values and SwiftUI field and column labels. Difference
headings retain a text cue. The [Italian guide](../GUIDA-MAC.md) lists
the shortcuts. Page Down initially left the viewport at the top. A local
responder now handles page movement and both endpoints inside the sheet.
An early refresh assertion ran before the key event was processed. The
probe now sequences navigation, refresh and verification.

## Reproduce on an unlocked Mac

    python3 -m scripts.check_mac_scale --compare
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

Three synthetic comparisons include a pointer run, a keyboard run and a
missing-revision run. The keyboard case uses a 620 × 660 point parent,
a 3,556-byte multiline description with accents and emoji, and an unbroken
512-character action. It checks all five pairs against native selectable,
read-only fields and their aligned, non-overlapping frames. Shift-Command-D
opens the comparison. Page Down, Page Up, End and Home move the viewport.
Command-R reads a newer revision and Escape returns to the intact draft.
Archive comparisons exclude only intentional fixture writes.

Local inspection of the synthetic sheet at both endpoints showed wrapping,
fixed column headings and the last deadline row. Native UI, card and five
focused tests passed. [Evidence](evidence/091.json). No clipboard use or
system accessibility changes. VoiceOver speech and reading order remain
unverified. The underlying selectable AppKit controls exposed no direct
accessibility labels in the local probe. SwiftUI labels alone do not
establish screen reader behavior. Next, verify both columns and empty
fields with VoiceOver in a user-supervised synthetic session.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/091.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
