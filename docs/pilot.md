# Two-project acceptance pilot

See the [ACC-047 acceptance review](acceptance-047.md) for verified scope and gaps.

Run from the repository root on a trusted local checkout. Use the already
bound developer session and included usage only. No additional developer,
model request, real project input or external write is needed.

## Rehearse offline

- `python3 -m unittest discover -s tests -p test_pilot.py` substitutes
  marker execution and process metrics. Check the two plans, rejected
  binding, duplicate project, partial log and missing measurement.
- `node --test tests/approvals.test.js` exercises simulated decisions,
  scope, expiry and quotas. These decisions cannot authorize real work.

## Run once with the current developer

Use `python3 -m scripts.check_pilot` with no arguments. The existing
[session controls](sessions.md) must confirm the account, workspace,
exclusive lock and included usage. On STOP, treat delivery as uncertain.
Do not retry automatically. Reconcile any partial work before a fresh run.
Temporary journals disappear on exit. Keep only the aggregate output.

1. Size Aurora's parallel plan and Beacon's serial variant using the same
   planning fixture. Both must recommend one developer. Token ranges and
   resource limits in the fixture are hypothetical.
2. Run separate offline drills for an interrupted sync and lost worker.
   The first discards a partial page. The second permits a single simulated
   retry and ends in manual review.
3. Deliver the fixed Beacon marker then Aurora through the local relay
   under single-use permissions. Verify both histories after reopening,
   including the acknowledgments. Reject a superseded route, a foreign
   cursor and replay. Output lists Aurora first, then Beacon.
4. Sample the pilot process once after delivery. CPU and resident bytes
   describe this process alone. A missing reading stops the check.

## Independent observations

Use `python3 -m acc.github --current --sync` for the real repository
read and `python3 -m scripts.check_alerts` for the existing dated receipt
window. Neither observation attributes tokens to the two markers. Project
columns require a separate check in GitHub.

The [recorded run](evidence/051.json) leaves acceptance false. Keep #47
open until a supported real assignment can be traced through approval,
handoff, logs, measured usage, sync and recovery. Require prior owner
authorization for any additional agents (#90). Match real usage receipts
to the assignment (#77). Never substitute estimates or missing values
for measured consumption. A local pass cannot authorize a release.

## Lost acknowledgment across two projects (iteration 053)

Run `python3 -m unittest discover -s tests -p test_disconnect.py` for the
offline cases. They substitute GitHub and marker execution. They still
use real local sockets and reopen disposable SQLite history.

For the integrated drill run `python3 -m scripts.check_disconnect` once
from the trusted checkout with the existing developer idle. This uses the
standard session lock, two fixed local commands, no model turns and one
read-only public GitHub sync. It checks the iteration baseline before
dispatch (#46 and #77 closed, #47 open). A changed baseline stops the
drill. Never reopen an issue to reproduce this historical check.

1. Size both fixture plans for one developer. Aurora's synthetic peer
   receives the successful marker result and shuts down its sending side
   before acknowledgment.
2. Reopen the private temporary journal. Require a pending result, reject
   both the original ticket and a replacement without executing either.
3. Deliver Beacon normally. Reopen read-only and verify both six-event
   histories. Aurora must end disconnected, Beacon acknowledged.

[Recorded outcome](evidence/053.json) covers a local transport failure.
The interrupted result remains unconfirmed. In real operation preserve
the pending record and seek manual review. Never infer acknowledgment
from exit zero. Do not retry on STOP. The drill uses no persistent user
journal, external agent or real project content. Prior #77 measurements
belong to a separate exchange and cannot be assigned to these commands.

## Resume after explicit review (iteration 054)

Run `python3 -m scripts.check_disconnect --resume` in an interactive
terminal for the same two-project rehearsal. It uses a fresh temporary
journal, the current developer lock and the read-only backlog check above.
It never opens the persistent user journal. The no-argument command still
stops at the pending result. The offline test command above now runs 13 cases.

1. Check that Aurora's original marker finished with exit zero, its
   acknowledgment was lost and Beacon confirmed. Type the displayed
   retirement phrase only to record the synthetic result as retired and
   unconfirmed. The script rechecks the developer before changing state.
2. After reopening, the drill rejects a second retirement, the old ticket
   and reuse of either identifier. A separate prompt authorizes one new
   local marker with a different task and correlation. Press Enter to stop
   at either decision. Piped input is rejected.
3. Before dispatch the drill rechecks the developer, ticket states and
   prior logs. It then reopens read-only to compare both histories,
   read the new events after the old cursor and verify all tickets are
   single-use. See the [recorded result](evidence/054.json).

This demonstrates resuming the project with new work. It cannot determine
whether an interrupted external operation took effect or resume arbitrary
work from a checkpoint. Do not retry on STOP. The two decisions are part
of the disposable exercise and grant no permission for real operations.

## Second interruption and process restart (iteration 055)

Run `python3 -m unittest discover -s tests -p test_restart.py` offline.
The tests substitute marker execution and session checks. The exit and
the subsequent Python process are real. Corruption tests modify only
new temporary fixtures.

Run `python3 -m scripts.check_restart` once from a trusted interactive
checkout for the integrated drill. It uses the same GitHub read and
backlog baseline as the disconnect drill. Each stage has a 240-second
limit. There are no model requests, additional developers or user data
inputs. The supervisor owns a temporary journal across both processes.

1. The first process runs the two-project scenario. After inspecting the
   synthetic outcome, follow the two prompts described above to retire
   Aurora's original result and authorize a distinct new marker. Declining
   either decision stops the drill.
2. The new marker completes locally. At the point where it needs the
   acknowledgment, the relay exits abruptly with code 73. The supervisor
   requires this exact exit before launching recovery.
3. A fresh interpreter reacquires the developer lock and verifies the
   current session. It reads the journal in a read-only transaction,
   checks SQLite integrity, checks the three ticket states and verifies
   the five events after Aurora's original cursor. The supervisor compares
   both earlier streams with their pre-interruption fingerprint in memory.
4. Expect the first Aurora ticket to stay retired, Beacon confirmed and
   the new Aurora result pending review. Replays and a replacement must
   be ineligible. No marker is executed by recovery. On STOP do not retry.

This test covers abrupt relay exit after a committed local result. It
does not simulate a machine power loss, a crash during an external write
or an independent review. An unresolved real ticket still needs operator
review. See the [recorded result](evidence/055.json).

## Stop before recording a result (iteration 056)

Use `python3 -m unittest discover -s tests -p test_restart.py` for both
restart scenarios. The offline suite uses synthetic provider messages,
temporary databases and real process exits. It also checks that a normal
completion, a missing stop acknowledgment or the exit code alone cannot
establish an interrupted worker.

For the integrated check use `python3 -m scripts.check_restart --before-result`
in an interactive terminal. The prerequisites, GitHub baseline, session
checks and two rehearsal decisions above still apply. Wait for available
GitHub reads before starting. Never retry a partially executed drill.

The fault is injected only for the new, separately approved Aurora ticket.
The exercise uses the fixed slow local command with networking disabled.
After observing its start and output, the harness requests cancellation.
It requires a stop acknowledgment and a nonzero worker exit in memory,
closes the local server, then exits the relay with code 74 before passing
the terminal event to the journal. The supervisor checks a separate stop
signal from the harness. No stop status is written into the ticket.

The fresh process sees only the order, start and output for the new ticket.
The three events must have matching identifiers and consecutive positions.
There must be no terminal event, result or acknowledgment. The ticket stays
in `dispatching` and requires review. Its outcome is unknown to recovery.
The operator must not infer success or failure from partial output. This
exercise does not establish the fate of an external worker after an
uncontrolled outage. The default command still covers the later interruption
after a committed result.

## Integrated local pilot (iteration 059)

Run `python3 -m unittest discover -s tests -p test_integrated.py -v` offline.
The tests substitute the GitHub read and marker command. They exercise the
actual project routes, event collector, usage writer and journal recovery.

For the local rehearsal, use `python3 -m scripts.check_integrated` from
the canonical checkout in an interactive terminal. The developer lock and
included-session checks apply. The read-only GitHub baseline requires
#46 and #77 closed and #47 open. All marker history is temporary.
No subscription endpoint or inference turn is started by the drill.

The planner uses two serial Aurora tickets and one Beacon ticket under a
one-developer limit. Estimates are provisional because token needs are
unknown. All three tickets use one private run reference. A synthetic peer
checks each order and result. The first Aurora acknowledgment is withheld.
Reopening must block replay and replacement while Beacon completes. Inspect
the two rehearsal prompts separately. Retiring the original leaves it
unconfirmed. Only the second decision authorizes a fresh local marker.
Press Enter to decline. Stop on any failure without retrying the operation.

Expect six ordered events per ticket, two confirmed fixture receipts and
unchanged earlier streams. The final JSON exposes only aliases and coverage.
Keep the revision with the record. The marker commands run locally. The
peer, decisions and token counts are rehearsal inputs. This cannot establish
live handoffs, real consumption or independent approval. The restart tests
separately cover actual process exits. No new live permission is implied.

## Subscription pilot preparation (iteration 060)

Run `python3 -m scripts.check_preflight` from the clean canonical checkout.
It accepts no arguments. It checks the developer lock, current session,
included-use flags, revision, backlog (#46 and #77 closed, #47 open) and
one-developer sizing. It reads account metadata and GitHub. It opens no
new conversation, executes no marker and starts no turn. A successful
report grants no permission and reserves no quota.

Run `python3 -m unittest discover -s tests -p test_preflight.py -v` offline.
The test transport feeds synthetic protocol messages through the subscription
parser, spending policy, project routes and private temporary journal. The
tests simulate the marker, account and GitHub. Iteration 060 originally used a workspace directory as its only replay
guard. The persistent decision check below now runs before that directory
is created.

### Proposed scope for a separate decision

One operator, one developer, Aurora then Beacon. Use one fresh ephemeral
conversation per project, one fixed local marker and at most two model
turns each (four total). Use synthetic identifiers only. No credit use,
purchases, external tools or retries. The ordinary subscription quota can
decrease. No remaining token count or invoice amount can be inferred.

Before enabling a live launcher, bind explicit owner consent to the reviewed
revision and exact scope. Persist its single use in a private location across
restarts. Check the same identity and included eligibility before opening each
conversation, before each turn and after each answer. Stop the entire pilot
on uncertainty, disconnect, unexpected tool request, changed scope, exhausted
limits or evidence mismatch. Preserve uncertain outcomes for review.

Before Beacon, reopen Aurora's journal and require a confirmed marker, six
ordered events, one matching receipt and known input and output. Missing
cache fields remain unknown. Recheck both streams after Beacon. Publish
only sanitized coverage. Never replay a task to obtain telemetry. This
preparation leaves live execution disabled and ACC-047 open.

## Persistent single-use rehearsal decision (iteration 061)

The [decision ledger](../scripts/pilot_consent.py) uses the existing private
journal for the local OS user and canonical repository. Its location is
independent of the checkout, current directory and disposable pilot history.
The CLI remains read-only. Only test setup registers a synthetic decision.
The decision text is predictable and cannot establish owner identity.

One decision covers one reviewed revision, Aurora followed by Beacon,
one developer, at most two included turns per project and no retry.
The ledger stores a digest of the repository, issue, rehearsal version and
exact decision, plus a spent flag. Registration never replaces an existing
row. The preflight checks run first. A single conditional update under
a SQLite write lock commits before workspace setup or transport creation.
Only the caller that changes one unused row can proceed.

- Missing, altered or spent decisions stop the rehearsal. Storage errors
  also stop it. A failure during preflight leaves the decision unused.
- A failure after the commit consumes the decision even if no turn started.
  Preserve the history and review the outcome. Never clear or restore a
  journal to retry. A lost or ambiguous commit requires review.
- This guarantee assumes the same intact private journal. It does not cover
  another machine, another OS user, tampering or restoration of old backups.
  Rehearsal decisions have no live authority or automatic renewal.

Run these from the repository root with Python 3.9+.

    python3 -m unittest discover -s tests -p test_pilot_consent.py -v
    python3 -m unittest discover -s tests -p test_preflight.py -v

Both suites use temporary journals. Two synchronized local processes compete
for one decision. Exactly one commits and the other is denied. An abrupt
process exit after commit is followed by a fresh process that must be denied.
No child process opens a conversation or acts as a developer.

## Owner gate for the two-project pilot (iteration 062)

No live execution was authorized or performed in this iteration. The existing
preflight remains read-only. For offline verification use only these checks.

    /usr/bin/swiftc -typecheck scripts/pilot_owner.swift
    python3 -m unittest discover -s tests -p test_live_gate.py -v
    python3 -m unittest discover -s tests -p test_pilot_consent.py -v
    python3 -m unittest discover -s tests -p test_preflight.py -v

The [separate launcher](../scripts/live_pilot.py) requires a future explicit
owner decision. Only after that decision, fetch main, compare its full SHA
with the reviewed revision and use the live module with its explicit live
flag and that SHA in an interactive terminal. A merge alone grants nothing.
The launcher checks clean main against the local tracking ref, the developer
lock, identity, included eligibility and GitHub baseline.

The [macOS helper](../scripts/pilot_owner.swift) requires Swift and fresh
device-owner authentication for the displayed scope. The operator must be
the authorized project owner using their own Mac account. macOS authenticates
the local user. It cannot verify GitHub ownership or permission given in chat.
Never enter a password in the terminal or provide one to the agent. Cancel
any unexpected request. The helper receives only the scope and returns it
on success. Denial, timeout or mismatched output stops the launcher.

After confirmation the launcher checks main and the developer again, then
atomically inserts a spent record for that revision in a separate live
namespace. A rehearsal record cannot satisfy this check. There is no
reusable pending live permit. The intact local journal limits use to once
per revision, including after failure. The same local trust and backup
limitations as in 061 apply. No protection against modified trusted code
or an attacker controlling the Mac is claimed.

The fixed route uses Aurora then Beacon, one developer, two ephemeral
conversations and at most four included turns in total. It can reduce the
remaining allowance. No purchases, credit fallback or automatic retries.
Only the fixed marker runs locally. No ChatGPT browser session is controlled.
The launcher preserves a private per-revision workspace alongside the journal.
Stop on any uncertainty and review it locally. Never erase records to repeat
a run. The report exposes coverage only and never accepts #47 automatically.

## Isolated macOS diagnostic (iteration 064)

Use `python3 -m scripts.check_macos --availability` for a non-interactive
policy check. Success means the Mac offers device-owner authentication.
It does not verify that anyone saw or answered a prompt.

With the operator present and a separate diagnostic request, run
`python3 -m scripts.check_macos --authenticate` from an interactive terminal.
Confirm only the macOS prompt beginning with “Verifica locale ACC-047 su macOS”.
Never enter a password in the terminal or chat. The diagnostic waits up to
180 seconds and never retries. It does not import the pilot, contact a model,
access the consent ledger or produce an authorization that the pilot accepts.

The launcher retains its own 90-second limit. It prints each stage to standard
error before starting it. The last stage shows where it stopped. A timeout
during macOS confirmation covers the entire Swift subprocess, including startup.
A timeout alone cannot establish whether the user saw the dialog. Cancellation
by the user and by the system have different labels. Unknown failures and
mismatched responses stop the process without exposing native messages.
A stop after the single-use record stage requires private review. Never repeat
the pilot for diagnosis or assume a missing receipt means no work occurred.

Offline checks use `/usr/bin/swiftc -typecheck scripts/pilot_owner.swift` and
`python3 -m unittest discover -s tests -p test_macos.py -v` plus the existing
launcher tests. Only the explicit diagnostic command requests authentication.
