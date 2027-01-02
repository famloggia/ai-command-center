# Iteration 072 — Personal Mac view verified

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#121](https://github.com/famloggia/ai-command-center/pull/121)
at cf8eb6286d83b14512f1807cb0144c3ce0661df3. GitHub confirmed the
[technical merge](https://github.com/famloggia/ai-command-center/commit/2e658dad8f1a13f03824ed35b8aefd9af135556c).
The merged tree matched the approved head. All 621 tests passed before
publication and on fetched main. The 071 dashboard reproduced byte for byte.
Privacy checks found only the four known #52 exceptions.

## Personal view

The owner authorized reading direct folder names only. A Finder double-click
on **I miei progetti.command** started the personal launcher. The desktop
controller could not inspect the Swift window directly. The owner confirmed
seeing the window and list. The original window was left open.

A separate in-memory comparison of the reader with a directory scan applying
the same visibility and link exclusions found an exact nonempty match.
Only names and the metadata necessary to identify eligible folders were used.
No project contents were opened by the reader. A separate local diagnostic
copy of the Swift view checked that the window was visible, that the attached
view's unfiltered list matched its input, and that searching each name found it.
The diagnostic window closed itself. These are model checks, not a manual
comparison of every rendered row or a keyboard test. No production code change.

The [aggregate record](evidence/072.json) contains no folder names, counts,
paths, screenshots or raw logs. No provider pilot, added spend, project data
removal, license, tag or release.

## Reproduction and reconciliation

Use a clean checkout of the reviewed merge for these offline checks.

    python3 -m scripts.check_release
    python3 -m unittest discover -s tests -p test_mac_projects.py
    /usr/bin/swift scripts/mac_projects.swift --check-ui

The five focused tests passed separately. The last command is the synthetic
alternative described in [071](iteration-071.md). For a personal check with
permission, follow the [Italian guide](../GUIDA-MAC.md) and verify the
read-only label and visible list locally. Do not publish the names.

[ACC-048](https://github.com/famloggia/ai-command-center/issues/48) stays
open in DECISION. Read-only sync returned 51 issues, 48 closed and eight
milestones. [Scoped progress](snapshots/072.json) remains 47/48 (97.9%)
overall and 5/6 (83.3%) for R7. No distribution decision changed.
