# ACC-038 · Dependency-aware dispatch

## Reproduce the local demonstration

Run from the root with Python 3.9+ using fresh names for both outputs.

    python3 -m scripts.check_dispatch sample-one handoffs.html
    python3 -m unittest discover -s tests -p test_dispatch.py

Open the report in a browser. Seven sequential processes reopen the same
SQLite journal. The first job survives a restart and a duplicate request.
The second waits through technical completion and a wrong-revision decision.
Only simulated acceptance of the correct revision releases it. The third
has no grant. The fourth lacks capability. The page omits private bindings.

## Using the simulator

These steps describe the original ACC-038 plan. For new plans with
`"recovery": true`, use [reconciliation](recovery.md) instead of finish
or fail. Existing journals retain their original semantics.

    python3 -m acc.dispatch --new sample-two < tests/fixtures/dispatch.json
    echo '{"events":[]}' | python3 -m acc.dispatch --resume sample-two
    echo '{"events":[{"seq":1,"action":"dispatch"}]}' | python3 -m acc.dispatch --resume sample-two

Use [the fixture](../tests/fixtures/dispatch.json) as the exact schema.
A new run accepts an immutable plan and events. Resume takes only events.
Use a fresh name after changing a plan. The journal lives in a dedicated
private directory under .acc. Keep it local, including its plan, receipts,
revisions and correlation IDs. Use only synthetic identifiers. Never send
credentials, payloads or personal information.

- One [team](team.md), one matching project, one [scheduler](scheduler.md)
  slot. Each issue has one task. Supply a complete acyclic dependency
  graph. Initial DONE requires closure and an accepted 40-character
  lowercase hexadecimal revision. Only TODO enters the queue. Other
  [workflow](workflow.md) states remain on hold.
- A grant names a specific issue, direct team slot and capabilities.
  Develop, test and review operations require developer, QA and reviewer
  roles respectively. Grants use lowercase operation names. Missing or
  incompatible grants cannot dispatch. These are simulated permissions.
- Use consecutive integer seq values starting at one. Dispatch attempts
  admission and allocation. Pressure follows the scheduler event schema.
  For finish or fail, copy issue, slot and correlation from pending.
  Finish also requires a revision and moves to VERIFY. To simulate a
  decision, send accept with the exact fields from verification and the
  next sequence number. Dispatch again to release eligible work.
- Only a matching failure permits a retry, with a new correlation. A
  second failure is terminal. An ambiguous outcome stays pending. A
  duplicate event never creates another assignment. Conflicting sequence
  reuse or gaps reject the batch. Resource pressure requires a new
  dispatch after recovery.

The simulation serializes writers in one SQLite transaction per batch
and reconstructs pending work from the log on each invocation. Replayed
receipts and sequence counts must match. This checks consistency within
a trusted local journal. It cannot authenticate decisions, detect all
external edits, reconcile separate journals or guarantee exactly-once
delivery to a real provider. No agent starts, GitHub writes or live
approvals occur. Real operation remains tracked in #90.
