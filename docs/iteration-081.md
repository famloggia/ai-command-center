# Iteration 081 — Quick actions and local history

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#130](https://github.com/famloggia/ai-command-center/pull/130)
at 301ee8b893d45c0da312f0652b4090d1e4590ca8. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/cc99801a60cb38a349d1523526d0dfb39a2acb98)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions

The [Today controls](https://github.com/famloggia/ai-command-center/commit/a7f3769d12d45ae3e12ecb9a26aa27e940e80d3e)
require a saved card without pending edits. Completing the current action
retains its text in history and frees the next-action field. The project
status and deadline stay unchanged. Postponement sets tomorrow by local
calendar day for absent, current or past dates. Future dates stay protected.
Planning a replacement requires an explicit save and implies no completion.

Both views expose read-only history newest first. Each new immutable revision
includes the operation and timestamp in the same record as the card.
Older versions retain their numbers without invented dates. The local
archive remains unencrypted. See the [Italian guide](../GUIDA-MAC.md).

## Reproduction on a Mac desktop

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    TZ=Europe/Rome /usr/bin/swift scripts/mac_projects.swift --check-ui
    python3 -m scripts.check_mac_card

Five focused tests passed. Synthetic checks covered duplicates, blank and
oversized actions, stale saves, dirty drafts, year rollover, leap day,
isolation and persisted history. Native automation activated all three
controls, entered a new action in the sheet and opened history. The quick
flow also passed in a separate 620 × 660 probe. An additional cross-version
check loaded a synthetic main record, appended a completion and verified
the original bytes. [Aggregate evidence](evidence/081.json).
No manual visual confirmation. Next consider filtering long histories.

## Reconciliation

Authenticated issue search returned 51 issues with #48, #52 and #90 open.
[Scoped progress](snapshots/081.json) remains 47/48 (97.9%) overall and
5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, provider pilot, added spend,
data removal, license change, tag or release.
