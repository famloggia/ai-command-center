# ACC-045 · Offline provider SDK v1

The [SDK](../acc/provider_sdk.py) connects the [adapter protocol](adapter.md)
to a [team plan](team.md). Use Python 3.9 or later from the checkout.
The example requires only the standard library. No subscription, account,
provider installation, network access or credential is needed.

    python3 -m acc.provider_sdk < tests/fixtures/provider_sdk.json
    python3 -m unittest discover -s tests -p test_provider_sdk.py

The [fixture](../tests/fixtures/provider_sdk.json) selects the same
synthetic developer and task for four independent sessions. Each case
uses a new correlation. No real agent starts.

| Example | Requested cancellation | Expected outcome | Polls |
| --- | --- | --- | ---: |
| basic | optional, unused | finish with cancel omitted | 1 |
| deferred | optional, unused | finish after one pending response | 2 |
| basic | required and invoked | unsupported before construction | 0 |
| deferred | required and invoked | cancelled after confirmed fail event | 0 |

## Plug in a trusted simulation

Use a zero-argument factory that returns a fresh [Adapter](../acc/adapter.py).
The example below is executable from the repository root. Replace the factory
in reviewed Python code to try a different simulation. No registry edit,
package discovery or dynamic import from input is required.

```python
from pathlib import Path
from acc.adapter import Attempt, Operation, Session
from acc.provider_sdk import Provider, DeferredExample, exercise, negotiate
from acc.team import parse

team = parse(Path("tests/fixtures/team.json").read_bytes())
session = Session(team.project_id, "agent_dev", "session_example")
job = Attempt(session, "issue_sample", "task_sample", "corr_example")
required = frozenset({Operation.SIMULATE})
optional = frozenset({Operation.CANCEL})
provider = Provider(1, frozenset({"developer"}), required | optional, DeferredExample)
agreement = negotiate(provider, required, optional)
assert not agreement.missing
report = exercise(provider, team, job, required, optional)
assert report["outcome"] == "finish" and report["polls"] == 2
assert report["activation_authorized"] is False
```

## Negotiation and operation

1. Declare version 1, an immutable set of supported team roles and the
   complete immutable capability set. SIMULATE is mandatory. CANCEL is
   optional. HANDOFF and EXECUTE are outside this offline profile.
2. Use disjoint required and optional sets. Negotiation performs no
   construction. Any missing requirement leaves enabled empty. Omitted
   optional capabilities are reported separately. Unrequested features
   remain disabled. No fallback or automatic retry occurs.
3. Exercise checks the project and planned member before constructing an
   adapter. Delegated slots are excluded. To invoke cancellation, require
   CANCEL and pass `cancel=True`. A capability declaration alone grants
   no authority.
4. Open from NEW to READY. Start SIMULATE and return a simulated start
   event in RUNNING. Poll at most twice. None means pending. A confirmed
   finish or fail returns to READY. Cancellation must return a simulated
   fail for the same attempt. Close from READY to CLOSED.
5. The runner checks state, capability stability, simulation flag and
   full attempt binding. A failed operation is distinct from an invalid
   response. The latter stops the exercise. A still-running instance
   cannot be reported as closed. Discard the isolated simulation and
   investigate before retrying. Two polls bound calls, not elapsed time.

## Input and trust boundary

The CLI accepts one JSON object on stdin up to 65,536 bytes, with a v1
team, one-based slot and 1–16 cases. Each case names basic or deferred,
required and optional operation lists and a Boolean cancel flag. Use
synthetic IDs only. Unknown fields, duplicate keys, module paths and
credentials have no supported input channel. Errors stop the command.
The report omits project, agent, session, issue, task and correlation IDs.

Factories run in the caller's Python process with its permissions. Only
use reviewed offline code. The SDK cannot confine third-party code or
verify provider claims. There is no live transport, credential handling,
cross-process replay protection or production acceptance. The adapter
contract still requires separate permission and isolation for real work.
