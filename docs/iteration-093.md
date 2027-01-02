# Iteration 093 — VoiceOver during refresh, gaps and recovery

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#142](https://github.com/famloggia/ai-command-center/pull/142)
at 28eb57f59477abe3acaf4a4378f57598a884206a was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/c718b9d24622ba63dbc92979af3f1f63b95986e5)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Design and test isolation

[Implementation](https://github.com/famloggia/ai-command-center/commit/1ffd0b0b142c40e7b0e86e9f57dbfb1b28351465)
requests an announcement after an explicit refresh while the original
window retains focus and VoiceOver is enabled. The message includes status,
revision information and draft preservation. No project names or field
values are included. The comparison remains read-only.

Only the generated test copy adds revisions. A fresh synthetic store
starts with two saved revisions and an unsaved draft named Luna. The first
refresh adds revision 3 (Stella). The next adds 5 (Terra) without 4.
The last supplies 4 (Marte) and reads the full chain through 5. The probe
checks original bytes before and after each step, the displayed model,
the message and the final draft. No revision is removed or overwritten.
The production app never fills a gap.

## Reproduce on an unlocked Mac

    python3 -m scripts.check_mac_scale --events
    python3 -m scripts.check_mac_scale --voiceover-events
    python3 -m scripts.check_mac_scale --compare
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

Follow the [Italian checklist](../GUIDA-MAC.md#aggiornamenti-vocali-del-confronto)
for the supervised command. The first automatic probe timed out before
the first refresh with a 600 ms startup delay. Allowing 1.6 seconds for
the native sheet and each shortcut resolved this in the local test.
A successful automated run verifies the message strings and state transitions.
Listener confirmation is required for speech.

## Results

The final automatic run exercised all three stages with VoiceOver off.
The messages matched and the app made no announcement requests while
the screen reader was off. The local draft, saved base and archive bytes
were preserved apart from the three expected fixture additions.
Three comparison regressions, native UI checks and five focused tests
passed. The owner confirmed hearing all three announcements, switching
VoiceOver off and selecting the return button. The Mac reported VoiceOver
off. The supervised process available for inspection was still running
with only the two initial revisions (Base and Sole). It had no stage or
dismissal output. We cannot link that process to the reported listening
sequence or claim a successful supervised exit check. The isolated test
process was stopped after verifying its identity. The two files were
identical before and after the stop. The three-stage integrity result
above belongs to the automated run. [Evidence](evidence/093.json).

The owner ended further VoiceOver work. No repeat listening session is
required for this iteration. Existing functionality remains in place.
A possible next step is a manual draft conflict workflow with a preview
and no automatic writes, subject to owner approval.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/093.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
