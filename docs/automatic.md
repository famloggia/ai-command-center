# Automatic subscription relay

From an existing trusted Codex session in this repository on macOS, use
`$acc-relay` where [repository skills](https://learn.chatgpt.com/docs/build-skills)
are available, or run the following command directly.

    python3 -m acc.automatic --demo

This opt-in check uses up to two model turns from the existing ChatGPT
allowance. It can reduce the remaining allowance. Run only with included
usage and no paid fallback. The offline release suite never runs live turns.
See [spending controls](costs.md) for the read-only check and stop conditions.

1. The developer binding checks the current checkout and thread and takes
   the local relay lock. A private stdio app-server uses the existing
   ChatGPT login in a disposable working directory. Only basic host paths
   are passed through its environment. No API key is supplied.
2. The client checks ChatGPT authentication, ordinary included usage and
   credit flags before creating the ephemeral thread and before each turn.
   Unavailable or incompatible usage data stops dispatch. The check cannot
   reserve quota or audit billing. The model sandbox is read-only with
   networking disabled for commands. Model requests require connectivity.
3. Two [structured turns](https://learn.chatgpt.com/docs/app-server)
   exchange a fresh synthetic order and a receipt. The existing bridge
   accepts only the exact order. Its separate command server runs the fixed
   marker. No pasted text, user commands or project contents are requested.
4. Require exit 0 and a matched receipt. If the marker succeeded but the
   receipt is missing, treat delivery as incomplete. Never replay a command
   to recover a missing receipt. The exchange has a 120-second response
   budget. No application-level retry or persistent listener is configured.

The orchestrator uses the [Codex service included with ChatGPT](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan).
It does not attach to an existing chatgpt.com conversation. Use the
[guided procedure](guided-relay.md) to test that distinct surface.
Do not present the fixture as arbitrary project execution, a global lock,
or proof of model interruption. Live validation used CLI 0.172.0.

## Controlled interruption and development trial

Both checks are opt-in. Each uses at most one included model turn and
requires the same account and checkout gates as the automatic demo.
Run from the root of a full checkout in an existing Codex session.

    python3 -m scripts.check_interruption
    python3 -m acc.trial --isolated

The first command creates a fresh ephemeral thread and rejects the current
developer ID. It interrupts only the turn it just started. Require both the
matching acknowledgement and the matching interrupted terminal notification
in either order. Timeout, disconnect, unrelated terminal or normal completion
is inconclusive. The original developer binding is checked again after exit.

The second command copies the progress module and two test files from
53784c5 into a temporary directory. Keep that commit reachable in a full
clone. The 256-node chain counts parent lookups, including validation.
The model sees the public traversal fragment and proposes three edits.
The runner accepts only syntax trees matching the reviewed optimization.
It writes local constants, never raw generated code, then reruns the same
eight tests and requires at most 512 lookups. The test process uses isolated
Python with an empty environment. The temporary directory is removed on exit.
This provides filesystem separation for trusted fixture code. It is not
a security boundary for arbitrary code. No change to the live calculator
is applied. Review a separate product change before adopting the optimization.

## Two additional isolated tasks

Run `python3 -m acc.cases --isolated` from the existing developer session
for two opt-in included turns. Keep commit 358bad6 in the full clone.
Each task has a new ephemeral thread, random ticket and fresh temporary
directory. The launcher checks the developer binding after each task.
Unknown fields, stale tickets and unverified outcomes stop the run.

- Release validation reproduces a misleading 100% for R1 when an incomplete
  issue has trailing whitespace in its release. The model selects a policy
  and supplies examples. Only rejection permits the locally authored guard.
  Six existing tests must pass before and after the edit.
- Color validation uses four model-designed strings as JSON data. The
  original registry and three reviewed mutations must produce distinct
  expected results for short, long and nonhexadecimal values.

No model text is executed. Temporary directories and isolated Python
separate trusted snapshots from the checkout. The calculator and registry
remain unchanged. A real release-label change requires its own data migration
review because existing snapshots might contain padded labels.

## Local project boundary

The relay checks the checkout root, the single locally configured origin
and its effective Git URL against the canonical repository. A second
cooperating process in a linked worktree must stop before contacting Codex.
The lock covers the shared Git directory for the duration of the exchange.
A second lock covers independent clones of the same canonical origin for the same local user. Clients that ignore these locks remain outside this scope.
A matching remote alone cannot authenticate a sender. The current thread
and included usage are checked separately.

    python3 -m unittest discover -s tests -p test_current_session.py
    python3 -m acc.current_session

The first command uses temporary repositories. The second reads session
metadata without initiating a model turn.

The marker exchange rechecks developer authorization before dispatch,
before sharing the result and after the receipt. Losing authorization
after dispatch cannot undo a completed command. Stop without retrying.

The second lock uses an empty owner-only directory named
`.ai-command-center-lock-<sha256>` under the operating system user's home.
Its suffix identifies the canonical origin. No session data is written.
The directory stays in place to keep one stable lock target. Never remove
it during an exchange. Closing the descriptor releases the lock, including
on process exit. Other machines, separate users and older versions that
only lock their own checkout are outside the independent-clone guarantee.

## Sender checks

    python3 -m scripts.check_sender

This opens an ephemeral channel without starting an inference turn.
The current developer's ChatGPT account email comes from local provider
metadata. The automatic endpoint must report the same value at startup,
before each turn and after a completed reply before releasing its content.
The comparison stays in memory and expires with the developer binding.
The relay never puts the address in a prompt, ticket, diagnostic or file.
Missing identity, changed account or unavailable usage stops the exchange.

This checks continuity of the signed-in account on a trusted local client.
It cannot distinguish people sharing a login, establish workspace membership
from an email, or authenticate the author of pasted or web messages.
Production project routing remains disabled. The offline two-project test
uses synthetic grants with identical task and correlation identifiers.

## Abrupt exit

The operating system releases both locks on process death. The regression
test kills only its disposable child after a readiness signal and checks
immediate reacquisition without deleting the lock directory. A new launch
must validate the developer again and use a fresh ticket. An interrupted
command may already have run. Never infer success, resume it or retry it
automatically. Reconcile any uncertain outcome before requesting new work.

## Project permissions and replay

The trusted launcher supplies one fixed marker ticket and its developer
binding per allowed synthetic project. Incoming JSON cannot register a
sender or add a permission. Both guided and automatic exchanges claim
the ticket before emitting the order. The claim is atomic and single-use,
even on failure. Revoking a project in the local policy affects only that
project. Authorization is checked before command dispatch, before sharing
the result and before confirming the receipt. Revocation cannot undo work
already dispatched or recall output already sent.

    python3 -m unittest discover -s tests -p test_permissions.py

This is an in-memory policy for a trusted process. Each launch creates
fresh random task and correlation identifiers. Old orders fail the new
challenge. No remote revocation service or
cross-machine deduplication is provided. The CLI only enables the demo.

## Persistent local marker history

Both launchers use one private SQLite file under the OS user's home in
`.ai-command-center-history-<origin digest>/markers.sqlite`. Independent
clones with the canonical origin share it. The directory is mode 0700,
the file 0600. Rows retain a sequence number, phase and SHA-256 digests
of the synthetic project, task and correlation keys. There are no raw
identifiers, prompts, addresses, command strings or results in the rows.
Keep this directory private and outside cloud sync. Retain the small
records while replay prevention is required. Deleting the directory or
restoring older data loses protection for missing records.

A committed reservation precedes dispatch. The same task or correlation
cannot be reserved twice for the same project, including after retirement.
An unresolved record also blocks fresh tickets before the next order.

    python3 -m scripts.review_marker status

- `dispatching` means the command may have run. Do not retry.
- `result` means marker exit 0 was verified but final confirmation was
  not recorded. Do not infer receipt.
- `confirmed` requires the matching receipt and final authorization.
- `retired` records a reviewed unresolved outcome without asserting success.

Only after independent review of the outcome and a decision to abandon the
old ticket, use the exact sequence and phase shown by status locally.

    python3 -m scripts.review_marker retire-reviewed SEQUENCE PHASE

This checks the developer binding and refuses stale review requests.
It never dispatches anything. If uncertain, keep the block. The check
requires the existing authenticated developer and available usage.
No automatic retry, remote history or semantic comparison of new tasks.
Use `python3 -m unittest discover -s tests -p test_journal.py` for
disposable restart tests.

## Rehearse manual review in isolation

Run each command separately from the authorized local developer session.
Each command starts one harmless fixed Codex marker, uses a disposable
journal and simulates a different communication failure. No model turn
or production history is involved.

    python3 -m scripts.check_review dispatching
    python3 -m scripts.check_review result

Wait for the independent marker check (exit 0) and the REVIEW line.
For this exercise only, type `retire-reviewed 1 dispatching` or
`retire-reviewed 1 result` to match the displayed phase. If the evidence
does not match, stop. The drill reopens the database, rejects the old
ticket and checks eligibility of a fresh ticket without executing it.
The temporary directory disappears even on cancellation.

In an actual incident use the status command above. Never copy example
numbers into a real review. Exit 0 alone cannot prove receipt. Without
evidence and a decision to abandon the ticket, leave the block in place.
