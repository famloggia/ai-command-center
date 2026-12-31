# ACC-037 · Scheduling rehearsal

From the repository root with Python 3.9+ run

    python3 -m acc.scheduler < tests/fixtures/scheduler.json
    python3 -m acc.scheduler_report queue.html < tests/fixtures/scheduler.json
    python3 -m unittest discover -s tests -p test_scheduler.py

Choose a new report filename. Open the HTML locally. The [example](../tests/fixtures/scheduler.json)
uses two synthetic projects and one execution slot. Four jobs finish
in 19 events. Starts occur in the order 2, 3, 2 (retry), 4, 1.
Peak simulated concurrency is one. The final allocations are zero.

## Limits

Supply a limits object and an ordered events array. Use only synthetic
positive integer job and project numbers. Set concurrency to the approved
worker count, capped by the [sizing plan](sizing.md). Use explicit CPU
units and memory in MiB reserved for this queue. A [resource sample](resources.md)
cannot establish available worker capacity. Missing or invalid global
limits stop validation. Each entry in projects is a per-project concurrency
cap, indexed from one. Zero disables that project. Capacity bounds all
outstanding jobs, including running attempts and queued retries.

## Event contract

- submit requires job, project, priority (0 highest through 3 lowest),
  cpu and mib. Each accepted job number is unique across the log.
  Impossible requests are ineligible. Under pressure or at capacity
  the sender retains the request and must resubmit after recovery.
- dispatch fills available slots without exceeding any configured limit.
  The project least recently served goes first among eligible projects.
  Priority breaks ties and orders each project's jobs. Waiting jobs
  improve one priority level every two starts. Equal ranks use arrival
  order. If the selected job needs resources held by running jobs, reserve
  its turn until those jobs release capacity. This can leave slots idle.
- pressure with enabled true pauses submissions and starts while allowing
  active attempts to finish. Use false and then dispatch to resume.
- finish and fail require job and attempt. A first failure returns the
  job to the queue for one retry. A second failure is terminal. A late
  or duplicate completion cannot release another attempt's resources.

Replaying a complete log reconstructs the simulated state. A dispatch
result describes why allocation ended. Inspect started for actual
allocations within that step. This single-coordinator model assumes
running jobs eventually report outcomes. It does not persist live leases,
launch agents, recover actual processes or provide distributed locking.
Queue limits apply to this simulation only. Live checks remain under #90.
