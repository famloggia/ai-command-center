# Iteration 094 — Guided conflict resolution on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#143](https://github.com/famloggia/ai-command-center/pull/143)
at b388be16559d08ec9795e43cc82553b7a315cbb3 was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/d0ec6a66931ef544ccd4080611db99e861c139e7)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Decisions and limits

[Implementation](https://github.com/famloggia/ai-command-center/commit/ac61f0e1560ae4c1cc2cb3597550d9b892a15ba7)
keeps comparison read-only. A conflicting, unsaved card has a separate
Risolvi action. The sheet requires a newer verified revision. Every differing
field needs an explicit choice. Matching values carry through. The five
fields appear in a separate preview before confirmation. Cancelling leaves
the original draft and archive intact. See the [Italian guide](../GUIDA-MAC.md).

Confirmation checks the in-memory draft, original saved base, revision chain
and previewed disk version again. A changed result uses the existing manual
save path with exclusive creation. If all resulting values match the disk,
a separate confirmation adopts the rechecked card without another revision.
This replaces the unsaved draft in memory. Unselected edits are not archived.
If a competing write invalidates the preview, the draft stays in memory and
the user must reopen the workflow. No automatic retries or history repair.
These checks do not protect against arbitrary external file manipulation
during a write or preserve unsaved drafts across application restarts.

## Reproduce on an unlocked Mac

    python3 -m scripts.check_mac_scale --resolve
    python3 -m scripts.check_mac_scale --windows
    python3 -m scripts.check_mac_scale --compare
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

## Results

The model probe exercised all 32 combinations, including empty optional
values. It rejected incomplete choices, an invalid date, an unchanged
revision number and a mismatch with the original saved note.

Four native runs clicked through the actual sheet in isolated archives.
They inspected the five preview values and checked existing file bytes.

| Case | Outcome |
| --- | --- |
| Cancel, reopen and combine draft description with disk status | No change on cancellation, exactly one new revision on confirmation |
| Another window saves after preview | Confirmation blocked, local draft retained |
| Keep the saved card | Conflict cleared, two original files unchanged |
| Revision 4 exists without 3 after preview | Gap detected, draft retained, no write |

The conflict probe uses a simulated competing writer. The separate
two-process test verifies simultaneous exclusive creation on the same
base. [Evidence](evidence/094.json).

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/094.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release. Next, exercise repeated conflicts and backtracking with long
values and active dashboard filters.
