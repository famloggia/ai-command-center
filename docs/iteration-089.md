# Iteration 089 — Concurrent Mac windows and draft protection

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#138](https://github.com/famloggia/ai-command-center/pull/138)
at 6593c6217e358ec6ab03358fa08f779570286b9e was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/227278a2b13806699a05da82a859b481ca732fe4)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Reproduce on an unlocked Mac

    python3 -m scripts.check_mac_scale --windows
    python3 -m scripts.check_mac_scale --saves
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

The [harness](https://github.com/famloggia/ai-command-center/commit/34126aea11d3cc51d3ae2987fb05dadfa0ef84c1)
launches two independent native processes per run with four synthetic cards
in a new shared private archive. The test copy pauses both background workers
after validation and immediately before exclusive creation on the first
card. Coordination markers stay outside the archive. The test stops if
the injection point changes. Production code remains unchanged.

## Results and decisions

In each of three runs exactly one window saved revision 2. The other
reported a conflict, retained its original base and local edit, refused
another save after retry and retained the draft after changing projects.
A stale quick completion on the second card could not clear the replacement
action. Recovery refreshed that clean card. Both windows then saved separate
cards. Each process checked all four original files byte for byte and
confirmed exactly two revisions per card. [Evidence](evidence/089.json).

The probes use real windows and invoke the model's save and recovery
methods directly. No manual clicks or visual confirmation. They exercise
specific interleavings on a local disk. They do not establish crash safety,
transparent draft persistence or protection against arbitrary external
rewrites. Three large-archive save runs and five focused tests also passed.

The [Italian guide](../GUIDA-MAC.md) explains how to preserve conflicting
edits before closing. Next, consider a read-only comparison of the local
draft with the latest saved version, leaving reconciliation to the user.

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The [snapshot](snapshots/089.json)
retains 47/48 accepted (97.9%), R7 5/6. [ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal, tag
or release.
