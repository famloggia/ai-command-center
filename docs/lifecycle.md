# ACC-034 · Local lifecycle rehearsal

From the repository root, use Python 3.9+ with the synthetic scenario.

    python3 -m acc.lifecycle < tests/fixtures/lifecycle.json
    python3 -m acc.lifecycle_report new-report.html < tests/fixtures/lifecycle.json
    python3 -m unittest discover -s tests -p test_lifecycle.py

Open the new HTML file locally. Choose a fresh name each time. The page
shows capabilities, final state and a numbered record of every request.
The JSON additionally records prior and current tasks and states.
Use synthetic task numbers. Keep private scenarios and reports outside Git.

## Inputs

Supply exactly a [team](team.md) object, a basic array of slot numbers
and an ordered steps array. Slots follow roster order starting at one.
Each step has a slot and an action. Only start and reassign require a
task (positive integer below 2^53). Only start accepts an optional
boolean fail_launch to simulate an adapter refusal.

| Action | Conditions and effect |
| --- | --- |
| start | A free slot, free task and running parent if present. Open a new session and dispatch SIMULATE. A failed launch closes its session and permits retry. |
| pause | Suspend a running slot. The session stays open and the task remains reserved. |
| resume | Resume the suspended attempt. |
| reassign | Give a paused slot a different free task after confirmed cancellation. Use a fresh correlation in the same session. |
| stop | Cancel a running or paused attempt and close the session. |
| finish | Poll a running attempt for completion and close its session. |

Basic slots use the original [mock adapter](adapter.md) and support only
start and finish. Other slots use a controlled mock with suspension and
cancellation. A parent must wait for active children, including paused
ones, before pausing or ending. Finish or stop descendants first.
These rules also apply to temporary roles. Invalid input stops the run.
Denied actions leave state unchanged and appear in evidence. Inspect
each result and cleanup_pending even when the CLI exits successfully.

The example refuses the first QA launch, retries it, blocks a premature
developer stop, assigns QA a new task, then closes all three sessions.
Remove the last step to observe a pending root session.

This rehearsal runs entirely in memory. It does not import authorization
from the team editor, start processes or providers, or persist sessions.
The controls describe mock capabilities only. Real provisioning, live
recovery and cross-process exclusivity remain unverified.
