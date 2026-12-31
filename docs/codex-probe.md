# ACC-015 · Bounded command pilot

Run `python3 -m acc.codex_probe` with the trusted Codex CLI on PATH
(tested with 0.172.0 on macOS). The optional check invokes
[app-server command execution](https://learn.chatgpt.com/docs/app-server)
over stdio. Each invocation uses a fresh temporary working directory,
HOME and CODEX_HOME with a minimal environment. The command policy is
read-only with networking disabled. No model request, login or thread
creation is part of the pilot. Do not remove sandbox restrictions on failure.

The trusted launcher binds a single synthetic Attempt to each connection.
EXECUTE is limited to printing a marker and optionally sleeping for five
seconds. There is no user command input. The output notification must match
the process ID before start is reported. The first run should finish with
exit 0. The second sends terminate after the marker and requires both an
acknowledgement and a nonzero exit. Exit codes can vary by platform.
A nonzero exit alone does not establish cause. Discard the connection
after any error. No automatic retry. Raw process data stays in memory.

These checks establish command transport and lifecycle only. The agent ID
is assigned by the synthetic launcher. A provider-attested developer
identity, per-project agent attachment and model turn cancellation remain
unverified. Do not enable inference until cost coverage is confirmed.
