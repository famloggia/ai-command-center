# ACC-019 · Local token accounting

Run `python3 -m acc.usage` for the existing demo project's read-only
summary. It performs no login, model request or network access. No journal
means usage history is unavailable. An older journal with no receipts
reports zero receipts and unavailable counts. Keep local results private.

## Scope of a receipt

The [automatic relay](automatic.md) uses a new ephemeral Codex thread per
exchange. For successful exchanges the launcher records one receipt after
the second verified answer and before reporting success. The source is
`codex.thread.total` and the unit is tokens. The endpoint accepts matching
thread and turn updates and keeps the last cumulative breakdown observed
before completion of the final turn. Intermediate snapshots and the
provider's "last" breakdown are never added. Without a final update the
receipt has unavailable counters. Late updates, failed attempts, other
clients and older exchanges are outside this measurement. No backfill.

Input, output, cached input and cache writes stay separate. Avoid adding
cache to input. A zero is a measurement. A missing counter has no numeric
value. For each counter, divide known by receipts for coverage. Subtotal
includes only measured values and total is available only at full coverage
with at least one receipt. Coverage describes the stored exchanges only.
No inference about price, remaining quota or account-wide usage is made.

The private marker journal adds token_receipts_v1 on first write. The
source and hashed thread identify a receipt. A changed scope or count
under that key fails instead of moving or replacing data. Project and
session/agent keys are digests. Raw IDs, prompts and arbitrary provider
fields are excluded from SQL. A persistence failure stops the launcher.
Do not rerun an exchange to recover telemetry.

## Reproduce offline

Run `python3 -m unittest discover -s tests -p test_usage.py -v`.
The tests use disposable journals. The issue #19 fixture writes A twice
and B once through record. Reopening the database and replaying the batch
leaves two receipts, output 10 (2/2), known input 10 (1/2), full input
unavailable. The same summary function serves the session and project.
A simulated Codex transport exercises the automatic launcher, including
early updates, repeated totals and missing final data. No provider call
is needed. [Iteration 052](iteration-052.md) separately verified one live receipt.
The owner accepted that scope in [iteration 053](iteration-053.md).
This does not establish attribution across multiple projects.

The [dashboard](dashboard.md) groups new receipts by UTC recording day. Older undated receipts remain in the lifetime summary.

[Manual retention](retention.md) can replace eligible details with daily totals. Both lifetime and dashboard views include archived counts.

## Verify one authorized exchange (#77)

Only after explicit approval for the included-use exchange, follow the
[automatic relay](automatic.md) once. A successful marker alone is
insufficient. The launcher requires a new receipt and reads it back by
source and thread digest, checking the project, channel, UTC window and
all four values against the final provider notification in memory.
Only field names appear in the confirmation. Missing input or output
prints UNAVAILABLE. Missing cache fields remain unknown. A duplicate
receipt or mismatch stops the exchange. Never retry for telemetry.

Then run `python3 -m scripts.check_alerts` read-only. Require PASS for
dated counters as well as a positive readback from that same exchange.
The dashboard check verifies daily and window aggregates independently.
Keep raw identifiers and counts private. The offline checks in
`python3 -m unittest discover -s tests -p test_receipt_check.py`
use only temporary fixtures and cannot prove provider delivery.

## Task attribution for ACC-047

The automatic demo binds its fresh thread before sending the first request.
For project routes, trusted code calls `acc.automatic.run_project` under the
developer lock with a fresh endpoint per task, a validated grant, the binding
check and a shared run identifier such as `run_fixture`. Keep that identifier
and each grant private for readback. The command line still permits only the
demo. No live pilot is authorized by this change.

The private journal stores digests in task_usage_v1. Each thread belongs to
one run, project, issue, task, correlation and session/agent channel.
The reservation survives a failure. Only a confirmed marker with a matching
acknowledgment can acquire a new receipt. An interruption between confirmation
and storage leaves usage unknown. Never retry for accounting.

On a reopened read-only journal, `acc.usage.task_usage(history, grant, run_id)`
returns four counters or None when no exact detail exists. A receipt with
missing fields retains those fields as None. Old receipts remain in aggregates
without inferred task links. Manual compaction of eligible demo detail leaves
the digest reservation for replay protection and removes per-task counters
from lookup. No automatic cleanup runs.

Run `python3 -m unittest discover -s tests -p test_task_usage.py -v`.
Aurora and Beacon deliberately reuse the same task and correlation aliases.
Temporary journals, synthetic answers, a simulated marker and fixture counts
exercise the project routes offline. They cannot establish live usage.
