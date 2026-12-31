# ACC-013 · Agent adapter contract

[Adapter](../acc/adapter.py) is a synchronous, provider-neutral Python
protocol for one session. Inspect capabilities before dispatch. HANDOFF
denotes task transfer, EXECUTE denotes real execution, SIMULATE is a
synthetic exercise and CANCEL requests cancellation through cancel().
Call start only for the first three operations if advertised. Missing
operations raise UnsupportedOperation and leave state unchanged.

| Call | Required state | Result |
| --- | --- | --- |
| open(session) | NEW | READY with immutable project, agent and session binding |
| start(operation, attempt) | READY | RUNNING and a correlated start event |
| poll(attempt) | RUNNING | None means still running. A finish or fail returns to READY |
| cancel(attempt) | RUNNING | If supported, return fail only on confirmed cancellation, otherwise report an error |
| close() | READY | CLOSED, terminal for this instance |

Attempts carry the session, issue, task and unique correlation identifiers
from [v1](contracts-v1.md). Wrong identity or reuse raises ValueError.
Invalid transitions raise RuntimeError. A retry needs a fresh correlation
and preserves task scope. Serialize calls. Only one attempt can be active.
A live implementation must independently authorize and resolve all references,
enforce cross-session uniqueness, handle disconnects and bind any work
payload through an authorized local channel. Identifiers alone grant no access.

The mock only advertises SIMULATE. Its first poll deterministically returns
finish or fail according to the constructor flag. All events are marked
simulated. No actual agent is launched. The simulation assumes trusted
fixture identities, retains correlation history in memory per instance and
cannot prove provider availability, isolation across processes, live costs,
cancellation or execution. Never use synthetic events as production evidence.
The v1 projection test supplies fixture timestamps and IDs in memory only.

Run from the root with Python 3.9+ using
`python3 -m unittest discover -s tests -p test_adapter.py -v`.

## Portable example

Use the [offline provider SDK](provider-sdk.md) for role binding,
capability negotiation and a second implementation with delayed completion.

## Local transport pilots

See the [bounded Codex command](codex-probe.md) and
[local MCP handoff](orchestrator-bridge.md) for optional checks.
Neither pilot enables inference.
