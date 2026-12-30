# Iteration 001 — Product charter & provider capability assessment

**Date:** 2026-12-30  
**Scope:** [ACC-001](https://github.com/famloggia/ai-command-center/issues/1), [ACC-002](https://github.com/famloggia/ai-command-center/issues/2)  
**Environment:** planning / development only. No product deployment or inference turn executed.

## 1. Product charter (ACC-001)

### Vision and users
AI Command Center is a local-first, provider-neutral control plane for people who manage portfolios of human–AI engineering work. The portfolio owner defines objectives, budgets, decision rights and acceptance; each independent project has its own orchestrator and one or more developer agents. The orchestrator recommends team composition (including a one-agent alternative) with rationale, uncertainty, parallelizable tasks, resource and coordination trade-offs; the owner can approve, change or reject it. Specialist agents can be persistent, temporary or subagents where supported. The interface serves portfolio owners, engineers, reviewers and QA specialists, and should be reusable across personal and organizational projects.

### In scope
- Multiproject registry, project isolation, portfolio and per-project dashboards, release history and evidence-backed completion.
- Authorized adapter contract, one orchestrator plus developer(s) per project, task dispatch and persistent correlation of session, task, event and evidence IDs.
- Live command lifecycle, process output and agent messages where the adapter reports them; visible freshness, errors, gaps and unavailable values.
- Measured token categories where surfaced, explicit estimates, resource sampling and usage by session/project. Never treat tokens as an exact subscription quota or monetary charge.
- GitHub Issues, milestones and Project status are the delivery source of truth; review, approval, validation and reconciliation after each iteration.
- Dynamic team recommendation, configurable agent count and role, concurrency limit, pause/resume/stop where supported; independent QA and branch/worktree isolation.

### Initial MVP and release sequence
The first usable increment (R0/R1) is a persistent project registry and verified-progress dashboard with synthetic fixtures clearly marked. R2 adds a supported real adapter round trip and live events; R3 adds measured telemetry; R4 synchronizes GitHub workflow; R5/R6 add approved team orchestration and scheduling; R7 validates hardening and portability. The MVP end-to-end gate is R0–R4 with one isolated orchestrator/developer pair per project and real supported telemetry; advanced team automation is a subsequent increment. Scope is incremental: do not advance a release past its verified dependencies.

### Explicit non-goals and boundaries
- Not a replacement for Codex, ChatGPT, GitHub or a full IDE; no scraping private provider internals, bypassing sandbox/approvals or sharing credentials between agents.
- No automatic paid API charges, hosted paid services, account upgrades or credit purchases. Default to existing authorized plan/local tools and stop rather than fall back to billed API. Plan entitlement is independently verified before inference.
- No public storage of secrets, local paths, private repositories, command arguments, raw user conversations or identifiable usage traces. Public project backlog documents the generic product only.
- No changes to unrelated existing projects, no uncontrolled parallel execution, no simulated activity presented as live, no automated production deployment without explicit policy and approval.
- Public repository does not imply a chosen open-source license. Licensing is an owner decision tracked separately.

### Success metrics and testable gates
| Metric | Proposed initial acceptance target |
| --- | --- |
| Delivery integrity | 100% of DONE scope items have linked evidence and acceptance; count and denominator displayed, no parent/subtask double count. |
| Project isolation | Zero cross-project event/workspace routing errors in the two-project isolation fixture; each event has known project/session identity. |
| Console fidelity | Every emitted synthetic/verified adapter command start/end has matching correlation ID or visible gap; unknown output is never fabricated. |
| Responsiveness | On local reference system with fixture load, p95 event-to-display latency <= 2 s; measure and report hardware/workload. |
| Usage integrity | Measured totals reconcile to provider-reported source for test sessions, duplicate event replay does not add usage; unavailable fields explicit. |
| Governance | All tested out-of-scope actions blocked or held for approval; paused/stopped states distinguish requested from acknowledged. |
| Cost policy | No additional paid purchases or API spend by default, verified entitlement and opt-in for any exception. |
| Recovery | Restart/restore does not lose committed project/backlog history; pending/failed work reconciled before retry. |
Targets are proposed engineering acceptance criteria, not measured current performance. Test failures remain VERIFY or BLOCKED; do not mark DONE from implementation claims alone.

### Governance and gates
TODO → DOING → VERIFY → DEPLOYED → DONE; BLOCKED and DECISION are explicit exception states. GitHub issue close is permitted only after verified acceptance and status reconciliation. Release goals require the associated milestone gates, tests, privacy review, versioned artifacts, changelog and owner approval for production or licensing. Round-trip test, cost, credentials, permissions and concurrency are separate from implementation capability. All state changes include actor, date, linked evidence and reason; secrets remain local.

## 2. Provider capability assessment (ACC-002)

### Reproducible, non-invasive checks
The following checks were executed against the installed desktop environment. They print local command help/version or attempt read-only Git connectivity; no Codex model request, login/credential change, or external agent launch was performed.

| Check | Observed result | Interpretation |
| --- | --- | --- |
| codex --version | CLI 0.178.0; warning about inability to create PATH aliases in the restricted environment. | Installed CLI identified; not evidence of provider entitlement. |
| codex --help | Lists exec, resume, fork, queue, app-server, sandbox; working directory and managed worktree flags exposed. | Candidate supported local interfaces. |
| codex exec --help | Noninteractive mode, JSONL output, resume/fork, workspace and sandbox flags present. | Candidate bounded-job adapter; no live event schema or inference verified. |
| codex app-server --help | Experimental local server, stdio and local socket transport options, protocol schema generation exposed. | Candidate event-stream/approval adapter. Do not bind a public port. |
| codex queue --help | Explicit thread and message arguments; optional resume. | Candidate existing-session handoff; requires authorized thread, not an unrestricted ChatGPT gateway. |
| git --version | Git 2.54.0 installed. | Local Git tooling available. |
| git ls-remote (authorized repository) HEAD | DNS resolution failed in the restricted execution workspace. | Local clone/push not verified; no bypass attempted. GitHub UI and read interface available separately. |
| GitHub repository metadata | Public repository and main branch verified; current connected identity has read, not push/triage rights. | Browser owner session used for authorized documentation and backlog writes; automation requires approved correct account and scope. |

### Supported integration candidates and decisions
| Interface | Strengths | Limitations / status |
| --- | --- | --- |
| Codex exec + structured JSONL | Small bounded jobs, simple stdout event collection, workspace/sandbox parameters | Installed help verified. Live event parsing, auth, token fields and cancellation need controlled fixture and real entitlement validation. |
| Codex SDK | Programmatic start/resume/streaming with documented interface | Documented candidate, not installed or tested here; evaluate package/runtime and plan terms. |
| Codex app-server | Persistent threads, streamed events, interruptions and approval handling via documented protocol | Experimental option observed locally; no server started. Validate protocol against pinned version and use local stdio only initially. |
| ChatGPT-based orchestrator | Existing product UI or explicitly authorized supported bridge can plan and review tasks | No general control of arbitrary ChatGPT conversations has been verified. A dedicated supported orchestrator adapter, real handoff and session isolation remain R2 acceptance gates. Manual supervised handoff is fallback. |
| Sign in with ChatGPT for third-party integrations | Officially documented preview flow for authorized plan usage | Preview constraints, registration/consent, availability, token renewal, entitlement and supported tools must be verified; do not reuse personal auth caches or assume paid-plan access. |
| GitHub API / CLI | Canonical issue/PR/milestone metadata, version control | Read verified for current connector; write access and clone from this executor unavailable. Owner browser writes verified; use authorized least-privilege GitHub account for future automation. |

### ADR-001 (provisional): adapter boundary
Use a provider-neutral capability interface with stable project/session/task/event IDs rather than assuming any proprietary agent internals. Start with deterministic mock and bounded Codex CLI JSONL adapter; assess app-server as the candidate for persistent interactive sessions, approvals and richer event streams. A live adapter is disabled until correct auth, workspace isolation, quota/cost policy, timeout/cancel and event fidelity are verified. Preserve sandbox and approval policy. Unavailable capability flags must suppress unsafe controls rather than silently fall back. Revisit decision after R2 pilot; no dependency or billing changes made.

### Unknowns requiring separate verification
- Correct isolated Codex auth path, included plan capacity and whether parallel sessions/subagents fit the account allowance; exact concurrency and subscription quota are unavailable in this check.
- Real ChatGPT orchestrator-to-Codex round trip; live command/event coverage, measured token categories, cache semantics, cancel/pause semantics, retry and restart behavior.
- Repo clone and push with authenticated, approved identity in a dedicated Codex workspace. No clone is claimed from failed DNS; no credential transfer or permission expansion executed.
- Provider-specific SDK/app-server protocol stability and supported OAuth integration prerequisites. Do not launch paid work or repurpose an unrelated running agent.

### References (public documentation)
- [Codex as a platform](https://developers.openai.com/blog/codex-as-a-platform): compares CLI, SDK and app-server approaches.
- [Codex app-server / Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source/codex-app-server): documented authorized-plan preview integration.
- [Preview limitations](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations): constraints must be respected.

## 3. Iteration decision and handoff
- ACC-001: acceptance criteria satisfied by the charter above; review the stored document and link evidence before closing.
- ACC-002: assessment and provisional ADR delivered; keep VERIFY pending confirmation of dedicated workspace and live entitlement/adapter capabilities; no live provider call was made.
- Next: use a dedicated checkout of the canonical repository (do not create a divergent repository); confirm correct GitHub identity, then complete R0 schema, repository conventions, threat model and test harness. Validate any real adapter with a synthetic, non-destructive task only after the owner or approved policy confirms quota and costs; never use another project's active agent.
- Start with one developer and one orchestrator sequentially: the foundation is dependency-heavy, parallelism adds coordination cost, and no real additional agent is required for documentation. Re-evaluate the team after contracts and isolation tests are ready.
