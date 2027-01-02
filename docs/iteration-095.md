# Iteration 095 — Repeated conflicts under dashboard filters

2027-01-02 UTC · macOS arm64 · DEV · One developer acting as orchestrator

## Integration

Owner-approved [#144](https://github.com/famloggia/ai-command-center/pull/144)
at b6c82a09c71bf8cfa335020384928fa6246bcd94 was merged locally with the
technical identity. The [merge](https://github.com/famloggia/ai-command-center/commit/fd0fe3bd0de898301e043d535df721b080718b7f)
matched the approved tree. All 621 tests passed before publication and
again on fetched main. GitHub confirmed the merge.

## Reproduce on an unlocked Mac

    python3 -m scripts.check_mac_scale --resolve
    python3 -m scripts.check_mac_scale --repeated
    python3 -m unittest discover -s tests -p test_mac_projects.py
    python3 -m scripts.check_release

The first command includes the four original scenarios and the three new
ones. The second runs just the new subset. Each run uses a private synthetic
archive. [Tests](https://github.com/famloggia/ai-command-center/commit/24859b93c1518d0cd7730050db2772ee6ec0943e)
exercise the existing Mac application without changing production code.

## Results and decisions

In each new scenario a draft based on revision 1 conflicts with revision 2.
The probe selects the draft, inspects the preview, returns with Indietro
and switches to the saved description. A simulated writer appends revision 3
before confirmation. The same sequence repeats with revision 4. Both stale
confirmations leave the draft and archive intact. The user must reopen the
sheet. On the third attempt the probe checks the final choice and confirms.

| Description at 4096 UTF-8 bytes | Final choice | Result |
| --- | --- | --- |
| Multiline with accents and emoji | Back again to draft | One new revision (5), selection retained |
| Unbroken text | Saved version | Revision 4 retained, selection retained |
| Multiline, both candidates paused | Saved version | Revision 4 retained, row leaves active results and selection clears |

The versions differ at the very end of the description. The probe checks
full native preview values including the shared 512-byte next action,
the final stored note, prior file contents and file count. Name search,
active status, high priority and reverse order stay set. Two matching rows
become one only in the paused case. A third project stays outside the search.

An early run found only four preview values on reopening. Allowing the
sheet to finish dismissing yielded all three passing scenarios. The test
checks dismissal and field readiness before interacting again. Timing and
button positions remain Mac-dependent. These tests inspect field contents,
not pixel-level readability or concurrent processes. [Evidence](evidence/095.json).

## Reconciliation

GitHub returned 51 issues with #48, #52 and #90 open. The
[snapshot](snapshots/095.json) retains 47/48 accepted (97.9%), R7 5/6.
[ACC-048](https://github.com/famloggia/ai-command-center/issues/48)
remains open in DECISION. No personal scan, added spend, data removal,
tag or release. Next, highlight differences near the end of long descriptions
and let users navigate directly to the differing text before confirmation.
