---
name: acc-relay
description: Run the AI Command Center synthetic subscription handoff when the owner asks to test the automatic ChatGPT-authenticated Codex relay.
---

Run `python3 -m acc.automatic --demo` once from this repository root in the
existing Codex session. This uses up to two included model turns and one
fixed local marker. Never supply command text or credentials. If the check
stops, report the last confirmed stage and avoid automatic retries.

Report success only on exit 0 with a matched receipt. Distinguish the
subscription-backed Codex exchange from access to a ChatGPT web conversation.
See [operating limits](../../../docs/automatic.md).
