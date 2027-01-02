# Iteration 069 — Mac demo and Italian guide

2027-01-02 UTC · macOS arm64 · Python 3.9.6 · DEV · One developer acting as orchestrator

## Integration

The owner approved [#118](https://github.com/famloggia/ai-command-center/pull/118)
at 258d4dd86ad9172bf7297dbc7ffbd9ea24d39b0a. The local [technical merge](https://github.com/famloggia/ai-command-center/commit/6d88ef7206d8de03dac46a97e4a33905d56a7a7b)
matched that tree. GitHub confirmed the merge. All 611 tests passed before
publication and on fetched main. The 068 dashboard reproduced byte for byte.

## Personal use

The [executable](../Avvia%20AI%20Command%20Center.command) starts the existing
loopback portfolio with in-memory synthetic data, an automatically assigned
port and the default Mac browser. The [Italian guide](../GUIDA-MAC.md)
covers navigation, manual opening, shutdown and troubleshooting. No installation,
background service, real catalog, new provider turn, extra spend, real data removal,
license, tag or release. The installed archive and runtime code are unchanged.

## Reproduction

From a clean checkout of [the change](https://github.com/famloggia/ai-command-center/commit/d3d417577f6c3c3682c109e49e2e30cc0f9dae72)
on a Mac with system Python 3.9+ run the following.

    ./"Avvia AI Command Center.command" --check
    python3 -m unittest discover -s tests -p test_mac_demo.py -v
    python3 -m scripts.check_release

The check printed Demo pronta from a different working directory. Five
focused tests passed including option rejection, browser failure, startup
failure and interrupt cleanup. The full suite passed 616 tests. The initial
test draft contained an accidental trailing command, corrected before commit.
Privacy checks retained only the four historical exceptions in #52.

The executable ran from a terminal. The browser launch command returned
success. Six loopback GETs returned 200, with Aurora and Beacon on the home
page. Control+C exited cleanly and the port stopped accepting connections.
Finder double-click and visual rendering were not independently verified.
See the [aggregate record](evidence/069.json). Roll back via reviewed revert
of the launcher, guide and tests. Stop the demo before changing branches.

## Reconciliation

Keep [#48](https://github.com/famloggia/ai-command-center/issues/48)
in DECISION and R7 open. This usability change does not satisfy the deferred
licensing or distribution criteria. Read-only sync returned 51 issues,
48 closed and eight milestones. [Scoped progress](snapshots/069.json)
remains 47/48 (97.9%) overall and 5/6 (83.3%) for R7. No release approval.
