# ACC-042 · Reconciliation and controlled retry

Run from the checkout using Python 3.9 or later.

    python3 -m scripts.check_recovery
    python3 -m unittest discover -s tests -p test_recovery.py

The demonstration uses synthetic data. Each step opens the same temporary
SQLite journal in a new connection. Expect hold at 30 seconds, hold when
the source is unavailable, one retry after a confirmed clean failure,
a duplicate, a late reply, then two manual holds. The second issue must
stay blocked on its dependency. No worker starts or external records change.

## Using guarded dispatch

Use [dispatch](dispatch.md) with a fresh name and add `"recovery": true`
inside the immutable plan. For example, with a new name each time,

    python3 -c 'import json; from scripts.check_recovery import scenario; print(json.dumps(scenario()))' | python3 -m acc.dispatch --new recovery-one

Keep the output private. Copy the three fields in pending to the outer
event. Independently supply a simulated authoritative observation for the
same project, issue, slot and correlation. The following example illustrates
the shape. Replace both example correlations with the corresponding values
from the simulation before passing it to `python3 -m acc.dispatch --resume recovery-one`.

```json
{
  "events": [{
    "seq": 2, "action": "reconcile", "issue": 1, "slot": 2, "correlation": "corr_example",
    "now": 31, "heartbeat": 1, "worker": "lost", "output": "none", "revision": null,
    "source": {
      "project_id": "project_demo", "issue": 1, "slot": 2, "correlation": "corr_example",
      "read_at": 31, "state": "DOING", "closed": false, "outcome": "failed_clean",
      "control": "running", "revision": null
    }
  }]
}
```

- Use increasing integer seconds across the scenario. Missing heartbeat
  (null) or age of at least 30 seconds flags a stale worker. A worker can
  be present or lost. Neither silence nor disappearance proves failure.
- Use null source for unavailable data. Read the source again at the current
  tick before retrying. Unknown outcomes and active work with lost contact
  hold the reservation. Send a new observation after checking the worker.
- Only failed_clean certifies termination without side effects. One retry
  requires a lost worker, no output, fresh matching open DOING record,
  running control and no resource pressure. It keeps the reserved slot
  and changes correlation in the same transaction. Use the new pending
  binding afterwards. Duplicate sequence numbers with identical content
  do nothing. Changed replays and sequence gaps reject the batch.
- Local output can be none, partial or complete. Only complete takes a
  local revision. A fresh complete source with a 40-character lowercase
  hexadecimal revision can recover missing local output into VERIFY.
  Any local complete revision must match. Only a separate simulated accept
  for that exact result permits DONE. Direct finish and fail are disabled.
- Partial results, conflicting evidence and an exhausted retry require
  manual review. Preserve the journal and artifacts, inspect worker and
  source records, and refer the decision to the owner. Manual holds persist
  across restarts. There is no automatic override or in-place reset.

This exercise trusts the operator's observations, including the clock,
workflow, clean failure declaration and control state. It does not poll
GitHub or providers, authenticate evidence or guarantee exactly-once
execution outside one journal. Live behavior remains tracked in #90.
