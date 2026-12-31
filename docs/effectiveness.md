# ACC-036 · Team effectiveness and review evidence

## Measure one local workload

From a clean checkout on macOS with Git and Python 3.9+ run

    python3 -m scripts.check_effectiveness

The first run of the [isolation tests](isolation.md) supplies a baseline
estimate for the second. Both must pass the same named tests in sequence
at the same revision. The script measures wall time with a monotonic clock
and cumulative child user and system CPU time with getrusage. Throughput
is completed tests per elapsed second. The change is relative to the first
run. The larger value for each duration becomes a conservative allowance
for the next comparable batch. Timing depends on the machine and its load.
Two runs do not establish a trend or measure developer productivity.
Provider token usage stays unknown. No agents or provider turns are started.

## Check a team record

    python3 -m acc.effectiveness < tests/fixtures/effectiveness.json
    python3 -m unittest discover -s tests -p test_effectiveness.py

The [simulation](../tests/fixtures/effectiveness.json) uses invented
identifiers and quantities. It compares four tasks in four versus five
seconds and 4500 reported tokens against 2500–4200 expected. The result
reduces the two-developer plan to one and revises the upper estimate to
4500 without raising the owner's budget.

For local data use operator_record mode and keep the input private.
Provide a [sizing scenario](sizing.md) with team and work, the issue
number and a [DEV delivery](evidence.md). Use the merge revision if
present, otherwise the proposal. Each optional QA or reviewer record
needs a distinct direct member of the corresponding role, the exact
revision, a separate evidence reference and a pass, fail or pending
result. A developer, delegated subagent or duplicate reference cannot
stand in for independent roles. The check validates declared roles and
references offline. It cannot authenticate identities or inspect the
linked content. A human must verify independence before acceptance.

The run binds one roster developer to that revision and a source.
List every planned task ID once in completed. Supply baseline and sample
for this same workload in elapsed_ms and cpu_ms. Do not convert duration
points into time. Use null for missing tokens. Zero means measured zero.
A missing receipt remains unknown. See #77 for provider verification.

## Decision limits

The assessment always limits planning to one developer. It withholds
even that suggestion for excluded or incomplete plans, failed evidence
or observed usage above budget. Missing reviews and checks stay visible.
A suggestion grants no approval, scheduling or execution rights. Neither
input mode verifies parallel execution. Simulated records and local
test timing cannot replace independent QA or live usage evidence.
