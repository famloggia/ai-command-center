# AI Command Center

**Sul Mac** fai doppio clic su **I miei progetti.command** per vedere le
cartelle di `~/Projects` in sola lettura. Aggiungi una prossima azione e una scadenza.
Premi **Oggi** per vedere le prossime azioni in ordine di urgenza.
Seleziona un progetto per completare un’azione, rimandare la scadenza
o pianificare il prossimo passo. **Storico** mostra le versioni locali.
Apri **Attività** per cercare nello storico di tutti i progetti visibili
e consultare le azioni completate oggi e negli ultimi sette giorni.
Usa i contatori per stato, alta priorità o scadenza, oppure cerca un nome. Salva le schede sul Mac senza
aprire file del progetto. Per i dati di esempio usa
**Avvia AI Command Center.command**. [Guida in italiano](GUIDA-MAC.md).

**Personal use for now.** The repository remains public. No software license
has been selected and no release is authorized. [ACC-048](docs/iteration-068.md)
and R7 remain open.

To check the synthetic portfolio from a trusted checkout without starting a
server or opening a personal catalog, run `python3 -B -m acc.portfolio --demo --check`.
See [local use](docs/distribution.md#personal-use-from-source).

**Status: R6 verified for local development. R7 in progress.** The
[adapter contract](docs/adapter.md) includes an offline simulation. A
[guided relay](docs/guided-relay.md) tests a synthetic exchange with ChatGPT
and the existing developer. The optional automatic pilot uses two subscription turns. No production release has been published.
See the [draft release notes](CHANGELOG.md) and [release and licensing review](docs/release-readiness.md).
The [two-project subscription pilot](docs/iteration-067.md) was accepted for sequential DEV use with separate local recovery checks.
See the [local project registry](docs/project-registry.md) and
[read-only GitHub verification](docs/github.md). Run
`python3 -m acc.github --current --sync` for a [backlog summary](docs/github.md#read-only-backlog-sync). See [recovery and local audit](docs/github.md#recovery-and-local-audit) and the
[workflow preview and approval guide](docs/workflow.md). One subscription receipt was
verified in [#77](https://github.com/famloggia/ai-command-center/issues/77).

Run `python3 -m scripts.check_release` in a clean checkout. See the [Definition of Done and release checks](docs/definition-of-done.md).

Public product backlog for a modular, local-first platform for human–AI engineering teams. The owner defines goals and approves critical actions; each project has a dedicated orchestrator and one or more authorized developer/specialist agents. Team size must be recommended with rationale and adjustable by the owner.

Live team operation and independent QA remain tracked under
[#90](https://github.com/famloggia/ai-command-center/issues/90).

## Install the local portfolio

Follow the [offline install and uninstall guide](docs/distribution.md).
See the [two-project pilot](docs/pilot.md) and the [ACC-047 acceptance review](docs/acceptance-047.md).
Run `python3 -I -S -B scripts/check_install.py` for an isolated rehearsal
with a temporary catalog and no third-party packages.

## Compare offline providers

Run `python3 -m acc.provider_sdk < tests/fixtures/provider_sdk.json` for the
[provider SDK example](docs/provider-sdk.md). Compare optional and required
cancellation without an account or external calls.

## Rehearse recovery

Run `python3 -m scripts.check_resilience` for the
[offline recovery drills](docs/resilience.md). The command uses only
temporary synthetic catalogs and accepts no external paths.

## Search local orchestration history

Use the [private timeline](docs/timeline.md) to import events, search offline
and generate a counts-only summary for review.

## Preview the scheduling queue

Run `python3 -m acc.scheduler < tests/fixtures/scheduler.json` for a
[local scheduling rehearsal](docs/scheduler.md) with one simulated slot.

## Preview a team plan

Run `python3 -m acc.team < tests/fixtures/team.json` for an offline
[role and parent check](docs/team.md). The example is synthetic.
No agent starts and no permissions change.

Run `python3 -m acc.sizing < tests/fixtures/sizing.json` to compare
[developer counts and constraints](docs/sizing.md) without launching work.
Open [the team editor](docs/team-ui.md) from Team demo in the portfolio or
generate a standalone page with `python3 -m acc.team_ui --demo team.html`.
Run `python3 -m acc.lifecycle < tests/fixtures/lifecycle.json` for an
[offline lifecycle rehearsal](docs/lifecycle.md) with simulated sessions.
Run `python3 -m acc.isolation rehearsal-one` to check [worktree isolation](docs/isolation.md)
with synthetic assignments in a fresh local Git fixture.
Run `python3 -m acc.effectiveness < tests/fixtures/effectiveness.json` for
[role separation, measured throughput and fallback](docs/effectiveness.md).

Run `python3 -m scripts.check_dispatch sample-one handoffs.html` to see
[dependency checks and recovery](docs/dispatch.md) across local restarts.
Run `python3 -m scripts.check_recovery` to rehearse
[bounded retry and manual escalation](docs/recovery.md) in a private simulation.
Choose fresh names for each run.

Open **Approvazioni demo** in the local portfolio or run
`python3 -m acc.approvals --demo approvals.html` to try
[autonomy modes and expiring approvals](docs/approvals.md).

Run `python3 -m acc.control_report controls.html < tests/fixtures/control.json`
to replay [pause, emergency stop and restart](docs/control.md) on a local counter.

## Test the automatic relay
Run `python3 -m scripts.check_costs` for a [read-only subscription check](docs/costs.md).

See [subscription relay](docs/automatic.md) for a one-command synthetic handoff.
See [local acceptance evidence and operator drills](docs/iteration-019.md).
See [local event collection](docs/collector.md) for privacy, replay and the isolated marker test.

See the [two-project routing pilot](docs/sessions.md) for restart and isolation checks.

See [local token accounting](docs/usage.md) to inspect coverage without starting a model turn.

See [private daily exports and retention](docs/retention.md) for CSV, JSON and consent-based cleanup.

## Iteration and release dashboard
See the [read-only dashboard](docs/releases.md) for verified totals, issue history and unresolved prerequisites.
Expand [delivery evidence](docs/evidence.md) for pull requests, checks and rollback records.

## Try the portfolio
Open **Consumi** for the [local usage dashboard](docs/dashboard.md) and [telemetry alerts](docs/alerts.md).

Use the optional [worker resource check](docs/resources.md) to measure local CPU, RAM and disk capacity.

Open **Console** for the [read-only local event stream](docs/console.md).
See [local startup and health checks](docs/startup.md). Select a project name for details.
Read [private access and local security limits](docs/hardening.md) before serving a real catalog.
Run `python3 -m acc.portfolio --demo` for a synthetic, local-only dashboard.
Open the printed address. Stop with Ctrl+C. See [portfolio](docs/portfolio.md),
[progress calculations](docs/progress.md) and [storage and recovery](docs/local-storage.md).

## Project links
- [Product backlog](https://github.com/famloggia/ai-command-center/issues)
- [Kanban board](https://github.com/users/famloggia/projects/1)
- [Milestones](https://github.com/famloggia/ai-command-center/milestones)

## Architecture (proposed)
- Portfolio and project registry
- Provider-neutral orchestration and developer-agent adapters
- Live command/message event collector with local persistence
- Token/resource telemetry with measured vs unavailable values
- Dynamic team designer, scheduler, approval queue and recovery
- GitHub-backed delivery governance and release evidence

## Delivery rules
- GitHub Issues and milestones are the canonical backlog. This board is a view, not a second backlog.
- Workflow: TODO → DOING → VERIFY → DEPLOYED → DONE. BLOCKED and DECISION are explicit exception states.
- DONE requires acceptance evidence; a merged PR is not automatically DONE. Reconcile status after each iteration, retain history, and distinguish DEV from deployed and verified production.
- Completion = verified DONE / eligible scoped issues; display numerator and denominator.
- Keep private workspaces, credentials, raw conversation logs and telemetry local. Never publish sensitive evidence.
- No paid API or paid service is required by default; provider capability, resource usage and token measurement must be verified, not invented.

## Roadmap
- [R0 — Foundation & governance](https://github.com/famloggia/ai-command-center/milestone/1) — Product charter, capability assessment, event schema, security baseline and release gates.
- [R1 — Portfolio & project registry](https://github.com/famloggia/ai-command-center/milestone/2) — Local-first multi-project registry, portfolio dashboard, project details and reliable progress.
- [R2 — Agent bridge & live console](https://github.com/famloggia/ai-command-center/milestone/3) — Isolated per-project orchestrator and agent sessions, event collection, conversation and command stream.
- [R3 — Telemetry & resource monitoring](https://github.com/famloggia/ai-command-center/milestone/4) — Measured token usage, resource sampling, quota uncertainty, cost guardrails and historical reporting.
- [R4 — GitHub & delivery management](https://github.com/famloggia/ai-command-center/milestone/5) — Issue, milestone, project and pull request synchronization, backlog reconciliation and release tracking.
- [R5 — Dynamic AI teams](https://github.com/famloggia/ai-command-center/milestone/6) — Team recommendations, agent lifecycle, specialized roles, subagents and isolated parallel work.
- [R6 — Orchestration & approvals](https://github.com/famloggia/ai-command-center/milestone/7) — Scheduling, execution controls, budgets, approval policy, recovery and dependency-aware coordination.
- [R7 — Hardening & portability](https://github.com/famloggia/ai-command-center/milestone/8) — Security, privacy, reliability, portable adapter SDK, installation, test and pilot acceptance.

Initial backlog: 48 issues, six per milestone. The owner deferred licensing and distribution. No release date is scheduled.

See [delivery conventions](CONTRIBUTING.md) for issue, branch, review and release practices.

[Domain and event contracts v1](docs/contracts-v1.md) include a local validator and synthetic fixtures.
