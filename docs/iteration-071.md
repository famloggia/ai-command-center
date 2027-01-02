# Iteration 071 — Personal read-only folder view

2027-01-02 UTC · macOS arm64 · Python 3.9.6 · Swift 6.3.3 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#120](https://github.com/famloggia/ai-command-center/pull/120)
at daa309445730d404726b566a9e6dc31ee5efbb76. GitHub confirmed the
[technical merge](https://github.com/famloggia/ai-command-center/commit/9cdfa30d86de5c9190ea62957e2e641ab2f0b332).
The tree matched and all 616 tests passed before publication and again
on fetched main. The 070 dashboard reproduced byte for byte.

## Scope

[Implementation](https://github.com/famloggia/ai-command-center/commit/d733613d9a158d17471cdd0bc50588c7bef1fa54)
and [Italian guide](../GUIDA-MAC.md). The regular catalog startup can
initialize or migrate data. To avoid any catalog write, this separate
source launcher presents a snapshot of immediate visible directories in
the current user's Projects folder. The parent of the checkout is the
basis for this convention. Names are folder labels, not verified repositories.
No file contents, project status, remote mapping or usage metrics are read.

The reader opens an owned directory without following a final symlink,
checks entries relative to its descriptor and excludes links and hidden or
unsafe names. Names travel via standard input to a native window.
This assumes a trusted Mac session. Anyone viewing the screen can see names.
There is no web listener, catalog migration, file export or automatic refresh.
The existing browser demo and installer are unchanged. Revert via a reviewed
revert of the launcher, tests and guide if needed.

## Reproduce with synthetic data only

    /bin/sh -n "I miei progetti.command"
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swiftc -typecheck scripts/mac_projects.swift
    /usr/bin/swift scripts/mac_projects.swift --check-ui
    ./"Avvia AI Command Center.command" --check
    python3 -m scripts.check_release

Five targeted tests passed. The UI check used three fictional names,
confirmed an attached visible window and checked the filter logic before
closing. The desktop controller could not inspect the initial synthetic
window, so verification used native assertions. No personal folder list
was loaded. Finder launch with actual data and manual keyboard input were
outside scope. [Evidence](evidence/071.json) contains aggregate results only.
All 621 tests passed. Privacy checks retained only the four #52 exceptions.

## Reconciliation

[ACC-048](https://github.com/famloggia/ai-command-center/issues/48) stays
open in DECISION. No provider pilot, additional spend, real data removal,
license, tag or release. Read-only sync returned 51 issues, 48 closed and
eight milestones. [Progress](snapshots/071.json) remains 47/48 (97.9%)
overall and 5/6 (83.3%) for R7. Consider further metadata only after
reviewing its source and privacy scope separately.
