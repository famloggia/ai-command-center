# Iteration 096 — Direct navigation through Mac text differences

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#145](https://github.com/famloggia/ai-command-center/pull/145)
at 0e84995999090af0dd2c2752d059355ad13467d9 was merged locally with
the technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/b77b08d521e1a7e657e45ec0f76f5fa9fe5840d3)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Design and limits

[Implementation](https://github.com/famloggia/ai-command-center/commit/0544897ad91a1b803d44f72f25da444da298ab08)
adds Differenze to comparison, conflict choices and preview when description
or next action differs. The two sides are always the original draft and
the saved snapshot. The panel cannot edit, refresh, resolve or save.
Closing it returns to the previous step. [Italian guide](../GUIDA-MAC.md).

Swift computes insertions and removals in the background on whole characters.
Adjacent edits appear together, with line numbers, up to 20 surrounding
characters per side, underline and yellow background. Empty spans use
⟨vuoto⟩. Previous, next and numbered jumps share one ordered list.
Repeated characters may allow multiple valid alignments. Inputs over
4096 UTF-8 bytes use one whole-field highlight to bound diff work.
Save limits and stale confirmation checks remain unchanged.

A popover prototype failed to launch under the project's Swift interpreter.
The final panel uses the existing sheet. The first general UI probe exited
at the initial row-count check. The unchanged rerun passed. Native probes
depend on window timing and button positions on an unlocked Mac.

## Reproduce

    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_scale --differences
    python3 -m scripts.check_mac_scale --compare
    python3 -m scripts.check_mac_scale --resolve
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

## Results

Three synthetic native probes opened the panel from the three entry points.
Each checked highlighted selectable text, moved forward and backward,
entered 3 and clicked Vai, then closed the panel. The draft stayed in
conflict at disk revision 2. The preview retained its selected description.
Cases included an unbroken run of 4050 letters, a difference on line 321,
a composed emoji, a missing span and navigation across fields.
Model checks covered canonical accents, empty strings, newline removal and
oversized drafts. Three comparison runs and five focused tests passed.
[Evidence](evidence/096.json).

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The
[snapshot](snapshots/096.json) retains 47/48 accepted (97.9%), R7 5/6.
[ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal,
tag or release. Next, exercise highly fragmented edits and make invisible
differences such as spaces, tabs and line breaks easier to distinguish.
