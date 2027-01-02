# Iteration 090 — Read-only comparison on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#139](https://github.com/famloggia/ai-command-center/pull/139)
at d2a70d1c3c706a35fd0ab3793eca31c4081f6b79 was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/92c69c4262e9e42036970b26873f639f946facb8)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Decisions and limits

[Confronta](https://github.com/famloggia/ai-command-center/commit/53af9f55d995e6ec7124cec99cf914aa4f13efa3)
is available on an unsaved card, including a conflicting draft. The sheet
receives a copy of the draft. It reads the validated revision chain in the
background on opening and on explicit refresh. It retains the highest known
revision while open. A read failure replaces the comparison with a diagnostic.
Leaving cancels pending reads. No editor binding, recovery, save or merge
is exposed through the sheet.

The fields are description, status, priority, next action and deadline.
The local column is on the left. The right column is a snapshot at read
time. Differences are tagged with text. Drafts remain in memory. Users
must copy changes before closing the main window. See the [Italian guide](../GUIDA-MAC.md).

## Reproduce on an unlocked Mac

    python3 -m scripts.check_mac_scale --compare
    python3 -m scripts.check_mac_scale --windows
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

In three separate synthetic archives a stale save established a conflict.
The native probe clicked Confronta, Aggiorna and Torna alla scheda. Test-only
appearance callbacks observed the five field pairs. Two runs supplied a new
revision with an empty action. One supplied revision 4 without 3 to verify
the gap warning. The probe compared archive bytes before and after each
interaction sequence, excluding intentional fixture writes. It checked the
original editor base, draft, revision and conflict on return. No personal
data or clipboard access. No manual visual confirmation or copy test.

Three two-process regression runs, native UI and card checks and five focused tests
passed. [Evidence](evidence/090.json). Next, check long multiline values,
emoji and keyboard navigation on a small display using synthetic content.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/090.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No added spend, data removal, tag or release.
