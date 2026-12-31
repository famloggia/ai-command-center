# Automatic subscription relay

From an existing trusted Codex session in this repository on macOS, use
`$acc-relay` where [repository skills](https://learn.chatgpt.com/docs/build-skills)
are available, or run the following command directly.

    python3 -m acc.automatic --demo

This opt-in check uses up to two model turns from the existing ChatGPT
allowance. It can reduce the remaining allowance. Run only with included
usage and no paid fallback. The offline release suite never runs live turns.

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
