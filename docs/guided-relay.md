# Guided ChatGPT and Codex check

This is an operator-assisted test of one synthetic task from this checkout.
The operator transfers two text messages and two JSON replies. The program
cannot authenticate who typed a reply. It does not automate ChatGPT, expose
a listener, provision developers or enable model turns in Codex.

## Prerequisites

Use the trusted Codex CLI (tested on macOS with 0.172.0), an existing
Codex session for this repository and an eligible personal ChatGPT plan.
Run inside that developer session from the checkout root. Do not copy
thread IDs between contexts or set an override. The check fails closed
if the installed protocol cannot report the required fields.

    python3 -m acc.current_session
    python3 -m acc.relay

1. Open a new unpersonalized temporary ChatGPT chat. Confirm text-only
   Instant is available and included before sending anything. Stop if a
   purchase, upgrade, credits or external access would be needed.
2. Transfer the first printed prompt as plain text. Check that the reply
   is a single JSON object for the exact synthetic marker. Enter the reply
   at the waiting terminal prompt without formatting or editing it.
3. Only on a match, the existing developer runs the fixed local
   [Codex probe](codex-probe.md) through the [bridge](orchestrator-bridge.md).
   Transfer the printed result to the same chat and enter its JSON receipt.
   Expect PASS and exit 0. Restore the original model selection.
4. An invalid reply, timeout, lost binding or unverified result stops the
   run. A missing receipt may follow successful execution. Do not resend
   a command to recover a missing acknowledgement. Review before retrying.

## Limits

The five-minute input window uses fresh synthetic task and correlation
values. Only the demo is allowed. No real project data, session identifiers,
transcripts or credentials belong in the chat or in public evidence.
A nonblocking lock on the shared Git directory excludes cooperating relays across linked worktrees.
A second lock covers independent clones for the same local user. Other users and noncooperating clients remain outside its scope.

The preflight reads ChatGPT authentication, ordinary included usage and
credit flags through the local app-server. It checks the current thread ID,
provider and canonical working directory via thread/read with turns excluded.
No thread content is logged. The metadata check cannot prove the current
turn's status or reserve quota. The separate command runs in a disposable
server, without credentials or a model. Its exit code is a process result.
Do not interrupt the active developer to simulate a turn cancellation.

See [shared usage](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-shared-usage-limits)
and [app-server](https://learn.chatgpt.com/docs/app-server).

The guided and automatic marker share [local outcome history](automatic.md#persistent-local-marker-history).
Review an unresolved marker before requesting another one. Never retry
an interrupted command to recover a missing receipt.
