# Iteration 092 — Supervised VoiceOver comparison on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#141](https://github.com/famloggia/ai-command-center/pull/141)
at 23c5cdfe83ed8e0aab8cd52bd3ac41f82ea8e5dc was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/f155d4fe291fc55a45b60d127bb459b89f371074)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Scope and reproducibility

The [supervised probe](https://github.com/famloggia/ai-command-center/commit/0eb95551e6ed9ce5684343ac89fb048c27e32501)
presents the production CompareSheet with a local draft and a newer
synthetic revision. It uses a fresh private directory and excludes personal
input and the personal archive setup. It does not activate the screen
reader, record audio or change system preferences.

    python3 -m scripts.check_mac_scale --voiceover
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

Follow the [Italian listening checklist](../GUIDA-MAC.md#prova-facoltativa-con-voiceover).
Listen for each field in draft-then-disk order. The description pair is
Luna and Sole. The saved next action and local deadline are empty.
Restore the original VoiceOver state and dismiss the comparison. The probe
checks the archive against the initial byte snapshot and reports whether
VoiceOver was detected while the sheet had focus. Successful process exit
alone cannot confirm pronunciation, labels or navigation order.

## Findings and follow-up

The synthetic comparison opened on Mac. VoiceOver was initially off.
Five focused tests passed. At the reporting checkpoint, the listening
session was pending. No spoken output, reading order or final dismissal
check is claimed. [Evidence](evidence/092.json). Keep the voice check
open until a listener confirms both columns, both empty fields and row
order. If the columns are ambiguous, record only the synthetic row and
the missing cue, then adjust the label and repeat the same probe.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/092.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
