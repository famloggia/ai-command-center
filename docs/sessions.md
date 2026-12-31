# Two-project routing pilot

Run `python3 -m unittest discover -s tests -p test_sessions.py` offline.
The suite substitutes the marker executor. It includes a separate Python
process that replaces one route in a temporary journal.

Run `python3 -m scripts.check_sessions` from the authorized Codex checkout
with the existing developer idle. No arguments. The command checks the
developer binding and included usage, holds the project lock and runs two
fixed local markers sequentially. No model request or second developer.
It uses synthetic orchestrator frames, separate callbacks and local Codex
command executions for Aurora and Beacon. Both reuse the same task and
correlation labels to exercise project scoping. No other checkout is opened.

Expect PASS for two six-event streams, restart, stale route, foreign cursor
and duplicate rejection. On STOP, check the binding and offline tests before
a fresh pilot. Temporary history is discarded on normal exit. The ordinary
relay and its persistent operator history are unchanged.

## Boundaries

Trusted setup calls `connect` once per attempt under the existing lock.
The returned function accepts only the channel's read and output callbacks.
A new connection replaces that project's random generation in SQLite.
The pilot checks it before input, on event writes and inside the dispatch
reservation. Partial streams require a fresh correlation. A pending
dispatch or unconfirmed result prevents replacement even with a new task.
Never clear real history to retry. See [collector](collector.md).

Restart here means replacing the local bridge connection and reopening
history. The pilot also resumes a stream after event three. It does not
test simultaneous developers, independent accounts, remote orchestration
or recovery from machine failure. Keep the pilot isolated from production.
