# Iteration 011 — Guided exchange and current developer binding

2026-12-31 · DEV only · One Developer Agent also performing orchestration

## Accepted local scope

The owner approved [#58](https://github.com/famloggia/ai-command-center/pull/58)
at 7853c14 for the local pilots only. Fetched [main](https://github.com/famloggia/ai-command-center/commit/2dcd8339870819d8b81c72cd6bdc461aeb587506)
matched the approved tree. All 64 tests passed. The separate commands
`python3 -m acc.codex_probe` and `python3 -m scripts.check_bridge`
reproduced exit 0, termination exit 137 and the correlated local result.
Both issues remain open as directed. No deployment.

## New evidence in [#59](https://github.com/famloggia/ai-command-center/pull/59)

On macOS with Python 3.9.6 and Codex CLI 0.172.0, the
[existing session check](https://github.com/famloggia/ai-command-center/commit/def346f33b55bf386fe892b550b4e875fed302e6)
verified the current thread and checkout using app-server metadata with
turns excluded. The protocol declares ordinaryUsageAllowed as backend
permission for included usage. The check requires explicit permission,
ChatGPT authentication and no available credit fallback. This is a point
in time check. It cannot reserve future usage or audit invoices.

The [guided relay](https://github.com/famloggia/ai-command-center/commit/dcb238d363dba5038a461af9004ec5355a8e9fdb)
was exercised using the [reproduction guide](guided-relay.md).
A temporary unpersonalized ChatGPT Instant chat returned the exact
synthetic order. The operator transferred the order to the waiting
relay, which rechecked the binding and ran the fixed sandbox marker via
the local MCP bridge. The command exited 0. The operator transferred
the result back and entered the resulting acknowledgement. A transient
connection interruption resolved without repeating the command. The
receipt matched the project, fresh task and correlation. The final binding
check passed and the relay exited 0. The chat was closed without saving.
No raw messages, account values or actual session identifiers are attached.

[Included Instant text usage](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-shared-usage-limits)
and the existing developer session were used. No paid API request, new
developer, credit purchase, public endpoint or change to another project.

Run `python3 -m scripts.check_release` in a clean checkout. 73 tests
passed including nine new offline cases covering scope, credit and identity
guards, exclusion, incorrect receipts, timeout and failed delivery. Historical
metadata exceptions unchanged under #52. The browser test is separate.

## Decisions and reconciliation

[Project](https://github.com/users/famloggia/projects/1) verified after
reload with 13 DONE, 1 VERIFY (#14), 4 BLOCKED (#15–#18) and 31 TODO.
R2 remains at 1/6 and scoped progress at 13/48. #52 is separate.

Review #14 as an assisted demo only. Matching JSON cannot authenticate
its author or prove automated cross-service delivery. For #15 the current
thread was verified but the marker ran on a separate disposable command
server. The lock covers cooperating relays in one root. It does not enforce
a global developer limit. Do not interrupt the active developer. A controlled
model turn lifecycle and interruption test still needs a separate authorized
test window within included usage. Keep #16–#18 gated on acceptance.
