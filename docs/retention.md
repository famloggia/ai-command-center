# ACC-023 · Local telemetry retention and export

The default is to keep detail indefinitely. Nothing runs on a timer.
These commands use only the authorized local relay in the existing
private journal. No login, network, model turn or other checkout is needed.
Run from the repository root with Python 3.9 or later.

## Read-only preview

    python3 -m scripts.telemetry preview --keep-days 30

Configure the window per operation from 1 to 36500 days, including today
in UTC. A 30-day window keeps today and the previous 29 days. The report
shows the first retained date, eligible receipt and event counts and a
local revision for confirmation. No settings are persisted.

Only dated Codex receipts and entire confirmed event streams older than
the cutoff qualify. A stream spanning the cutoff stays intact. Undated
receipts, unresolved or retired operations, unconfirmed events, other
channels and the command recovery ledger remain untouched. Host resource
snapshots are transient and have no stored history here.

## Private daily exports

Use a new filename in an existing owner-only directory outside the
repository. Replace PRIVATE_DIR with that directory. Never share raw files
or commit telemetry. Daily patterns may still disclose activity.

    python3 -m scripts.telemetry export PRIVATE_DIR/daily.json
    python3 -m scripts.telemetry export PRIVATE_DIR/daily.csv

An export reads the live and archived totals together. Only UTC dates,
event counts, receipt counts and known token subtotals with coverage
counts are exported. No commands, output, IDs, digests, paths or prompts.
An empty CSV field or JSON null marks unavailable data. Compare each
_known count with receipts before treating a subtotal as complete.
Keep cache reads and writes separate from input and output. Undated
receipts remain in the lifetime summary only. Files are created with
owner-only permissions and existing destinations are never overwritten.

## Archive and purge with consent

Stop launchers and readers first. Only proceed after the owner accepts
the exact scope and loss of detail. A daily export cannot restore detail.
Use a verified private backup first if restoration may be needed.

    python3 -m scripts.telemetry compact --keep-days 30

Review the new preview in the terminal. Cancel with Enter or Ctrl+C.
Only the exact prompted phrase in an interactive terminal allows a write.
The revision is checked again inside a write transaction. If the selection
changes, start over. There is no unattended confirmation flag.

The same transaction retains daily counters in telemetry_daily_v1, removes
eligible detail and verifies all daily aggregates before commit. Failures
roll back. Local fingerprints in telemetry_seen_v1 prevent duplicate usage.
telemetry_streams_v1 prevents replay of retired event detail and reuse of
event cursors. Resume from zero if an old cursor was removed. The console
shows retained detail only. The dashboard and lifetime counts include
archived totals. This is logical removal. SQLite pages, backups and exports
may still retain data. No secure erasure or automatic backup is promised.

Do not downgrade a compacted journal to code unaware of these tables.
For rollback stop writers, retain the journal and use a reviewed compatible
fix or an explicitly approved restore. Never replay a command to rebuild data.

## Reproduce safely

    python3 -m unittest discover -s tests -p test_retention.py -v

These tests use temporary directories only. They exercise interactive
confirmation, stale selection, UTC boundaries, incomplete coverage, replay,
scope, cursor safety, private exports, rollback and aggregate verification.
