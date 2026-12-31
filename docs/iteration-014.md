# Iteration 014 — Automatic handoff and two isolated tasks

2026-12-31 UTC · DEV · One developer also acting as orchestrator

The owner approved [#61](https://github.com/famloggia/ai-command-center/pull/61)
for verified features only. Fetched [main](https://github.com/famloggia/ai-command-center/commit/358bad6cca66f44f8ab895cc48afe4ef6f903c05)
matched the tree of 2427c61. All 94 tests passed on main.

## Evidence for [#62](https://github.com/famloggia/ai-command-center/pull/62)

- [Relay](https://github.com/famloggia/ai-command-center/commit/76594757157762fb29c5f3b3c4ad0595d2ad1401)
  holds up to 32 early events for correlation, rejects reused turn IDs and
  stops reuse after disconnect. An early completion prevents a late interrupt.
- [Cases](https://github.com/famloggia/ai-command-center/commit/9f73c8186de3c94862713a7201334b4865505048)
  passed via `python3 -m acc.cases --isolated` on macOS with Python 3.9.6
  and Codex CLI 0.172.0. Two included subscription turns used separate
  temporary threads and disposable copies pinned to 358bad6. No API key,
  purchased credits or billing audit. See [reproduction steps](automatic.md).
- A completed R1 item and an unfinished item labelled `R1 ` with a trailing
  space yielded 100% for R1 when both were intended for the same release.
  The selected local guard rejected padding. Six tests passed twice.
  Check compatibility with historical imports before changing #10.
- Four model-supplied strings covered valid mixed case, five digits, seven
  digits and a non-hex character. They caught three distinct deliberate
  validator defects. Both tasks used reviewed local code. The repository
  calculator and registry remain unchanged.
- `python3 -m scripts.check_release` passed 104 tests on the integrated branch.
  No new privacy findings. Three historical exceptions remain tracked in #52.

## Acceptance assessment

| Issue and criterion | Evidence and remaining work |
| --- | --- |
| #14 authorized project messaging and correlation | Partial. Tickets bind replies in this repository. Independent sender authorization and routing across projects remain unproven. |
| #14 real round trip | Passed for the pilot. [Guided chat](iteration-011.md) and [automatic subscription exchange](iteration-012.md) are separate paths. The latter runs through Codex app-server with ChatGPT sign-in. Direct chatgpt.com automation remains unverified. |
| #14 errors and disconnects | Covered by offline stop and disconnect tests. |
| #15 one attached developer per project | Partial. Current thread identity and a local checkout lock cover this run. Test exclusion across clients and worktrees before acceptance. |
| #15 identity, lifecycle and exit | [Worker](iteration-010.md) exits 0 and 137 are separate from model status. [Interrupt](iteration-013.md) verified acknowledgement, matching terminal event and developer recheck. |
| #15 harmless execution and preservation | Passed for these isolated tasks and the release suite. |

## Reconciliation

[Board](https://github.com/users/famloggia/projects/1) checked against R2.
#13 is done, #14 and #15 remain open in VERIFY, #16–18 remain blocked.
R2 stays at 1/6. Overall 13/48 done, 2 in verification, 3 blocked and 31
pending. #52 is tracked separately. No deployment or acceptance change.

Review #62 for the pilot only. Retain the fixture commit. Before closure,
define whether the subscription route satisfies the sender requirement
and prove project-wide exclusion using synthetic worktrees.
