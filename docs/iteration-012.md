# Iteration 012 — Automatic subscription relay

2026-12-31 · DEV only · One developer with orchestration responsibility

## Approved scope on main

The owner approved [#59](https://github.com/famloggia/ai-command-center/pull/59)
for the verified guided workflow. [Published main](https://github.com/famloggia/ai-command-center/commit/33ed73a2658b63023a96b1b0823f82c9270443db)
matched 56d30fd. All 73 tests passed, along with the session preflight and
local bridge check. No issue closure or deployment was authorized.

## Review evidence

[PR #60](https://github.com/famloggia/ai-command-center/pull/60) includes
the [subscription endpoint](https://github.com/famloggia/ai-command-center/commit/f8936e9fa73591c3f553600a8582c02380fb735f)
and [automatic relay](https://github.com/famloggia/ai-command-center/commit/1fb70504bf091536f32880178ceb01c08c529f1e).
On macOS, Python 3.9.6 and Codex CLI 0.172.0, one live run of
`python3 -m acc.automatic --demo` completed without operator transfer.
The ephemeral thread returned a structured order, a separate local command
returned exit 0 and the second turn produced a matching acknowledgement.
The original developer binding was rechecked. The repository skill passed
validation and appeared enabled in skills/list. See [instructions](automatic.md).

The release check `python3 -m scripts.check_release` passed 83 offline
tests including ten new cases for cost gating, scope, lifecycle, tool
requests, malformed input, missing receipts and duplicate dispatch prevention.
No new privacy findings. Existing historical exceptions remain under #52.

## Decisions and limits

The live pilot used two model turns through Codex with ChatGPT authentication
and explicit included-usage checks. No API key, purchased credits, public
listener or account changes. Allowance can decrease. No invoice audit.
Local desktop control was unavailable for Shortcuts. The implementation uses
the supported app-server and avoids browser automation. It cannot attach to
a separate ChatGPT web conversation. Model turn interruption was covered by
a simulated status only. The previous real command termination is distinct.

The reloaded [Project](https://github.com/users/famloggia/projects/1)
showed 13 DONE, 2 VERIFY (#14 and #15), 3 BLOCKED (#16–#18) and 31 TODO.
R2 remains 1/6 and overall scope 13/48. #52 is separate. Keep both pilot
issues open and review the limited transport scope before any merge.
Next verify interruption on an isolated authorized fixture and determine
whether a separate ChatGPT client is required for acceptance.
