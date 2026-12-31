# ACC-016 · Local marker events

Both marker launchers use the same local collector. Run the offline suite
from the repository root with Python 3.9 or later.

    python3 -m unittest discover -s tests -p test_collector.py

For the optional integration check, use the existing trusted developer
session and Codex CLI described in [automatic relay](automatic.md).

    python3 -m scripts.check_collector

The test supplies synthetic messages, executes the fixed local marker once
and uses a disposable private journal. It closes the reader after three
events, resumes, then replays all six records without executing the command
again. No model request is needed.

## Observation and privacy

The local launcher supplies a validated attempt. Only the matching marker
order, verified start, marker output, exit code, developer result and
acknowledgement are retained as structured events. Start is observed when
the complete marker arrives. Times are local UTC observation times.
Unexpected stderr is recorded as redacted. Errors are fixed categories.
No arbitrary conversations, credentials, exception text, commands or raw
provider identifiers are stored. Unknown text is replaced before SQL.
Two unrecognized payloads at the same position are therefore equivalent
after redaction. Tests check both SQL statements and the resulting file.

The private [SQLite journal](automatic.md#persistent-local-marker-history)
gains an additive marker_events_v1 table on first use. Task and correlation
aliases are derived from project-scoped digests. Session and agent filters
also use digests. Keep the database local and out of version control.
Events persist alongside the marker history. See [manual retention](retention.md) for confirmed stream cleanup.
No automatic purge or production conversation logging is enabled.

## Reconnect

Use acc.collector.resume(history, session, cursor, limit) from a trusted
local client with the authorized session. Start at zero and retain the last
returned cursor per session. A page contains up to 500 records. A cursor
from another session or a missing stream fails closed. For producer replay,
use Collector.append with the original one-based position and typed input.
An identical normalized event preserves the original timestamp. Gaps,
scope changes and conflicting reuse fail without advancing the stream.
The collector records observations. The journal remains authoritative
for command recovery. Never dispatch a command to reconstruct missing data.

This is an internal stream, separate from the [v1 export](contracts-v1.md).
The live console belongs to #17. Stop launchers before rollback.
Keep the private journal intact. After compaction, follow the
[compatible recovery procedure](retention.md). Never delete the journal
to clear events.
