# ACC-031 · Project team plans

Run the offline example from the repository root with Python 3.9 or later.

    python3 -m acc.team < tests/fixtures/team.json

The [synthetic plan](../tests/fixtures/team.json) has one orchestrator,
one developer and a temporary QA subagent reporting to that developer.
The result shows plan-only mode, counts for all six roles and a list
of numbered positions. The third position points to the second, which
points to the first. These numbers follow input order and apply only
to that preview. The CLI omits agent and project identifiers.

## Plan format

Supply a single JSON object with version 1, project_id and a members list.
Use the same project and agent identifiers as the [adapter](adapter.md).
Every member belongs to that project. Keep private plans outside Git.
All five member fields are required.

| Field | Meaning |
| --- | --- |
| agent_id | Unique within the project plan |
| role | orchestrator, developer, qa, reviewer, security or devops |
| lifetime | persistent for ongoing work or temporary for a bounded assignment |
| parent_id | null for the orchestrator, otherwise an agent in this plan |
| subagent | Boolean indicating a delegated role, independent of lifetime |

Exactly one orchestrator is the root. At least one developer is required.
Specialists are optional. A direct member reports to the orchestrator.
A subagent can report to the orchestrator or another member. Every chain
must reach the same root. Input order is unrestricted. Duplicate keys,
duplicate identifiers, missing parents, cycles, unknown fields and
unrecognized roles stop validation. No approval or execution fields exist.

## Integration and limits

Call `acc.team.parse(raw)` with a complete plan to get an immutable Team.
Its `member_for(session)` checks both project and agent against an
[adapter session](sessions.md). This lookup grants no authority.
The contract_role property maps the four specialist functions to
specialist for [v1 records](contracts-v1.md). Plan details stay separate
from the event contract.

A plan describes possible assignments. It does not record running agents,
provide independent review, reserve capacity, expire assignments, persist
a roster or change the single-developer lock. The [size comparison](sizing.md)
uses this plan as a baseline. Owner approval and provisioning remain separate. The CLI uses only
standard input and output and makes no service requests.

Run `python3 -m unittest discover -s tests -p test_team.py -v` offline.
