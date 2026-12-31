# ACC-032 · Explainable developer counts

Run the offline comparison from this repository with Python 3.9 or later.

    python3 -m acc.sizing < tests/fixtures/sizing.json

The [example](../tests/fixtures/sizing.json) uses invented estimates.
One developer is recommended because the owner limit is one. The two
developer alternative would save three points but cannot be selected.
No process, permission, subscription or project setting changes.

| Planned developers | Duration points | Coordination included | Token range | Memory MiB | Limits exceeded |
| --- | ---: | ---: | --- | ---: | --- |
| 1 | 14 | 0 | 2500–4200 | 768 | None |
| 2 | 11 | 1 | 2800–4500 | 1536 | Owner |
| 3 | 13 | 3 | 3400–5100 | 2304 | Owner, CPU, memory, tokens |

## Inputs and assumptions

Provide a JSON object with a [team](team.md) and work for the same project.
The comparison counts developer roles only. The orchestrator and specialists
stay fixed. Reserve their resource needs before setting limits. Keep private
scenarios out of Git. Standard output omits task, project and agent IDs.

- The work object declares project_id, an owner_limit on developers and
  sizes to compare. The current count, one and two are always included.
  An alternative can appear for comparison even if excluded.
- Provide cpu_slots as available worker capacity and free_mib as the memory
  budget. worker_mib is the positive estimated memory per developer.
  Use null for unknowns. A [resource sample](resources.md) is a single
  observation. CPU utilization and disk space cannot establish free RAM
  or authorized concurrency.
- token_budget is a planning ceiling. Each task supplies tokens as a low
  and high estimate or null. Use comparable [usage receipts](usage.md)
  when available. Do not add cached input twice. Estimates are supplied
  locally, never inferred from the subscription or converted into fees.
- Enter nonnegative integer pair_points and pair_tokens to estimate total
  coordination per developer pair over this scope. For N developers the
  model charges N × (N − 1) / 2 pairs. The inputs are assumptions, not
  observed provider overhead.
- Each task has a unique positive integer id, positive complexity points,
  a depends list of prerequisite IDs, a parallel boolean and normal or high
  risk. Include the full unfinished dependency graph, omitting completed
  prerequisites. Unknown references, duplicates and cycles fail validation.

## Reading the result

Tasks whose prerequisites are complete form one wave. High-risk and
nonparallel work runs alone in the estimate. For the other tasks, place
the largest task first on the least loaded developer. Each wave finishes
before the next one starts. Sum wave durations and pair overhead. This
conservative heuristic may miss overlap between waves. Points compare
scenarios under equal worker speed and are not elapsed hours.

The model ranks allowed alternatives by duration, preferring fewer developers
on a tie. Inspect excluded_by on every alternative. The token ceiling uses
the upper estimate, including coordination. An incomplete range stays null.
Known subtotals can still exclude an option. Unknown resources or tokens
exclude expansion and leave at most a provisional one-developer estimate.
A measured zero remains binding. If even one developer exceeds a limit,
recommended_developers is null. A range is a planning assumption, not a
statistical confidence interval. No outcome grants approval to start work.

Use `acc.sizing.recommend(team, work)` with a validated Team for local
integration. Run `python3 -m unittest discover -s tests -p test_sizing.py -v`
for reproducible alternatives, exclusions and uncertainty checks.
