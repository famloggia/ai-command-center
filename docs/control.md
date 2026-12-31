# ACC-040 · Cooperative pause, resume and emergency stop

From the repository root with Python 3.9+ run

    python3 -m acc.control < tests/fixtures/control.json
    python3 -m acc.control_report controls.html < tests/fixtures/control.json
    python3 -m unittest discover -s tests -p test_control.py

Choose a fresh filename. Open the HTML locally. The slider, navigation
buttons and event numbers replay recorded responses. The page has no
connection to a running worker. In the [demo](../tests/fixtures/control.json)
compare events 14 and 15 for the project stop. Event 20 shows the fresh
session paused. Event 26 confirms the agent stop at counter value three.

## Request contract

Supply a nonempty array of objects with target (project or agent), action
and owner (boolean). There is one synthetic project and one counter.
A separate local thread handles commands serially using the [lifecycle
double](lifecycle.md). Each step increments the in-memory checkpoint once
through the single-slot [scheduler](scheduler.md). No user code runs.

| Action | Behavior |
| --- | --- |
| step | Advance by one only with dispatch open. |
| pause | Hold this scope and suspend the active attempt. |
| resume | Require owner true. Release only this pause. Any stop prevents resume. |
| stop | Close admission immediately. Cooperatively cancel and close the attempt. |
| restart | Require owner true and a confirmed stop. Replace this hold with a pause. The final stop cleared creates a fresh session and correlation. |

The most restrictive hold wins. Each scope must release its own pause.
Restart retains the counter within this run. A separate resume is required.
The owner flag models a decision for this local exercise. The [approval
demo](approvals.md) grants no live permissions.

## Acknowledgements and failures

The Python Controls context exposes request and collect. A requested
event carries a sequence number and the last confirmed state. Collect
the response for that number. The controller checks the matching worker
receipt and adapter state before reporting success. Pending commands
close admission. A stop may supersede a pending non-stop request. One
already submitted finite step can finish before cancellation takes effect.

A timeout reports unknown and keeps admission closed. Collect the same
request again to check for a late reply. A failed or inconsistent receipt
also leaves the state unknown. Only a stop can be submitted after that
failure. No automatic retry occurs. A new process starts a separate
exercise and does not restore prior state.

This local exercise cannot interrupt external processes, control live
providers, authenticate decisions or guarantee termination of a hung
worker. No signals, process identifiers or destructive commands are used.
Live controls and independent confirmation remain tracked in #90.
