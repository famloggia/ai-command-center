# Iteration 087 — Missing revisions and write protection on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#136](https://github.com/famloggia/ai-command-center/pull/136)
at 5c7413c9c45c8556dbbf25ebde8c10240ecf7c4c was merged locally using the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/53e9d8753b827e5b94e5b01309a7297ab8822e45)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions and limits

[Implementation](https://github.com/famloggia/ai-command-center/commit/7d2de99638f704feb71627634c3ca4099e0fba6f)
indexes revision numbers once per batch in the validated private directory.
The first absent revision before a later entry or a known card revision
raises a numbered warning. Activity excludes the entire affected history.
A retry reads only that project's contents after indexing archive names.
Manual saves and quick actions recheck the full project chain, revision
number and saved note against the editor base before exclusive creation.
No automatic gap filling. See the [Italian guide](../GUIDA-MAC.md).

An absent final revision with no surviving later entry and no known baseline
cannot be detected on a fresh launch. Checks do not guarantee atomicity
against arbitrary external changes during a write. Rechecking a long chain
is synchronous. Next, measure save latency and evaluate background validation
while keeping the final consistency check and exclusive creation.

## Reproduce on an unlocked desktop away from midnight

    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_scale --mixed
    python3 -m scripts.check_mac_scale
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

The synthetic generator creates numbered records directly to avoid quadratic
setup. Sparse tests deliberately skip numbers without deleting files.
The actual save path rejected a missing first revision, a gap appearing
after opening, a known missing tail and an altered editor base. Quick
completion also stopped. The draft survived recovery against a newer base.
A distant suffix was detected without iterating to that number.

Three mixed runs passed. One retained the incomplete JSON case. Two omitted
revision 8 while revision 9 existed, then supplied 8 from the fixture writer
to exercise Dashboard and Activity retry. The tests compared expected bytes,
two drafts, filters, order and selection. Three uniform runs with 10,000
revisions passed. [Aggregate evidence](evidence/087.json). No manual visual
confirmation.

The initial summary probe found no table at its fixed 450 ms check.
The desktop test now waits up to five additional seconds for the reader
to finish and both rows to appear. All six card phases passed on rerun.
The native UI checks and five focused tests also passed.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/087.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
