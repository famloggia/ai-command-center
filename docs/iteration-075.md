# Iteration 075 — Manual project notes on Mac

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#124](https://github.com/famloggia/ai-command-center/pull/124)
at db5a0358d91da41f89e8814f5fcc826aa84673db. The
[technical merge](https://github.com/famloggia/ai-command-center/commit/3ad68b427cd1e53ee3142cf88d9adf33b5293d3f)
matched the approved tree. All 621 tests passed before publication and again
on fetched main. Only the four historical #52 exceptions were found.

## Decisions and limitations

The [Mac card](https://github.com/famloggia/ai-command-center/commit/45587c5dcbf87b02c13545af3a58c7f0e55d319d)
offers a description and manual status and priority menus. Drafts stay in
memory across row changes and filtering. Explicit save creates a private
archive outside Projects. Each revision uses exclusive creation, keeping
prior versions and rejecting stale saves. The reader and demo are unchanged.
No project content access, GitHub status update or inference is involved.

The exact name determines the key. A rename starts a separate history and
reusing a name retrieves its previous notes. Local text is unencrypted.
Each open reads the saved revisions for that card. Storage grows with saves.
Invalid or interrupted records block editing to protect history. No automatic
repair or removal. See the [Italian guide](../GUIDA-MAC.md).

## Verification

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui

The five reader tests passed. The separate Mac check uses generated names
and a fresh temporary archive. It exercises native selection, text insertion,
model changes to both menus, save and reload, isolation, conflicting saves,
size limits, links and damaged records. A separate local storage probe wrote
all three synthetic fields and retrieved them in another Swift process.
Directory and file modes were 0700 and 0600. See [evidence](evidence/075.json).
No personal scan or manual button test. Next, exercise both menus, the save
button and the unsaved draft warning interactively with synthetic data.

## Reconciliation

Read-only sync returned 51 issues, 48 closed and eight milestones.
[Scoped progress](snapshots/075.json) remains 47/48 (97.9%) overall
and 5/6 in R7. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No spend, provider pilot, personal data removal,
license change, tag or release.
