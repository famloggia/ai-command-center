# ACC-044 · Offline recovery drills

From the checkout root with Python 3.9 or later, run

    python3 -m scripts.check_resilience
    python3 -m unittest discover -s tests -p test_resilience.py

The command accepts no paths or flags. It uses a fresh temporary directory,
two synthetic projects, local SQLite files, simulated dispatch and a mocked
network transport. Two disposable child processes exit abruptly on purpose.
Only the parent command's exit status describes success. Expect exit 0
and one JSON object. Compare it with [the reviewed result](evidence/048.json).
A failed check stops the exercise without a success report. No account,
real registry, external repository or provider is needed.

| Scenario | Evidence required |
| --- | --- |
| Interrupted edit | A child exits before commit. Reopening retains the exact project, change and observation rows. |
| Migration rollback | A version-zero fixture reaches version one inside an open transaction. After abrupt exit the original schema, version and row remain. Two subsequent opens produce one baseline. |
| Failed read | The first attempt loses connectivity between milestones and issues. A single permitted retry starts from the first page. The incomplete milestone is absent. |
| Damaged copies | Reject a truncated copy and a structurally valid SQLite file containing an empty observation. Neither may create a recovery directory. |
| Backup and recovery | Restore the good snapshot in a new directory after a later edit. Compare every row with the saved state. Edit the restored project and verify its sibling, source catalog and backup remain unchanged. |
| Telemetry | Reopen a synthetic journal read-only. Confirm independent receipt totals and a daily export limited to the authorized channel. No compaction runs. |
| Dispatch | Reopen after each observation. Ignore duplicate and late responses. Retry once after a confirmed clean failure and require manual review on exhaustion. |

## If verification stops

Preserve the source, failed copies and last known good backup. Stop writers.
Follow the [storage guide](local-storage.md) to verify a trusted backup in
a **new** private directory. Compare observations, archived projects and
history before choosing that directory. A restore cannot include edits after
the snapshot. Keep the original available for investigation. Never repair
by replacing the only copy.

Startup verification, backup, JSON export and restore now read all historical
observations. Malformed JSON, duplicate keys, invalid fields or a mismatched
timestamp can block these operations. Padded legacy release names remain
unchanged on disk. A temporary trimmed copy checks the remaining fields.
New imports still reject padding. Large histories may take longer to verify.

These drills cover interrupted transactions, not loss of power or physical
media. Rollback after a committed migration requires the pre-upgrade copy.
The network is simulated. Catalog backups exclude workspace files and the
separate telemetry and dispatch journals. Valid-looking but incorrect values
may pass structural checks. This is local DEV evidence only.
