# ACC-014 · Local handoff pilot

Use `python3 -m scripts.check_bridge` with the prerequisites of the
[Codex probe](codex-probe.md). This starts a disposable client and
`python3 -m acc.bridge` over private stdio. The only task is the fixed
synthetic marker. Expect a correlated result and exit 0. No ChatGPT turn
or external listener is involved.

The bridge implements a small subset of MCP
[lifecycle](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle)
and [tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools).
A trusted launcher selects one attempt per channel. The stdio entry point
always selects the demo. Possession of the inherited pipes is the local
trust boundary. IDs are routing checks, never authentication. The client
initializes, lists tools and submits acc_probe with the exact advertised
scope. No additional command, message text, path or credentials are allowed.
The bridge consumes the grant before dispatch and compares the terminal
attempt and exit code. Disconnects or mismatches fail without retries.
Discard the process after any transport error. State is local to one run.

Do not expose these pipes as a network service. This pilot cannot authenticate
a ChatGPT workspace, authorize real projects or prove a ChatGPT round trip.
A [supported ChatGPT connection](https://developers.openai.com/plugins/deploy/connect-chatgpt)
requires a separately authorized transport and identity binding. Confirm
zero incremental cost before any live inference. Keep external access off.
