"""Guided, synthetic ChatGPT handoff. No browser control or paid API calls."""
import json
import secrets
import select
import subprocess
import sys
import time
from dataclasses import replace

from acc.bridge import Bridge, DEMO, VERSION, arguments, execute
from acc.current_session import bound
from acc.journal import journal
from acc.permissions import MarkerPermissions
from contracts.v1 import unique_fields


def receive(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0 or not select.select([sys.stdin], [], [], remaining)[0]:
        raise TimeoutError
    line = sys.stdin.readline(1025)
    if len(line) > 1024 or not line.endswith("\n"):
        raise ValueError("invalid frame")
    return json.loads(line, object_pairs_hook=unique_fields)


def exchange(grant, recheck, permissions, history, read, emit, factory=None):
    permissions.claim(grant, recheck)
    history.ready(grant)
    events = history.collector(grant)
    if factory is None:
        factory = lambda attempt: Bridge(attempt, lambda item: execute(item, events.emit))
    try:
        _deliver(grant, recheck, permissions, history, read, emit, factory, events)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError,
            subprocess.SubprocessError, KeyboardInterrupt) as exc:
        reason = "incomplete"
        for category, label in ((TimeoutError, "timeout"), (ConnectionError, "disconnected"),
                                (PermissionError, "denied"), (ValueError, "invalid")):
            if isinstance(exc, category):
                reason = label
                break
        events.emit("error", reason)
        raise


def _deliver(grant, recheck, permissions, history, read, emit, factory, events):
    scope = dict(project=grant.session.project_id, task=grant.task_id,
                 correlation=grant.correlation_id)
    order = dict(scope, action="run_marker")
    emit("Synthetic relay test. As orchestrator, issue this one fixed marker request "
         "to the local developer. Reply only with this JSON on one line, without markdown: "
         + json.dumps(order))
    if read() != order:
        raise ValueError("invalid handoff")
    events.emit("orchestrator", order["action"])
    bridge = factory(grant)
    bridge.request(dict(jsonrpc="2.0", id=1, method="initialize",
                        params=dict(protocolVersion=VERSION, capabilities={},
                                    clientInfo=dict(name="acc-guided", version="1"))))
    bridge.request(dict(jsonrpc="2.0", method="notifications/initialized"))
    permissions.verify(grant, recheck)
    history.reserve(grant)
    reply = bridge.request(dict(jsonrpc="2.0", id=2, method="tools/call",
                                params=dict(name="acc_probe", arguments=arguments(grant))))
    result = reply["result"]
    if reply["id"] != 2 or result["isError"]:
        raise RuntimeError("unverified dispatch")
    terminal = json.loads(result["content"][0]["text"], object_pairs_hook=unique_fields)
    if (terminal != dict(arguments(grant), phase="finish", exitCode=0)
            or type(terminal["exitCode"]) is not int):
        raise RuntimeError("unverified terminal")
    history.advance(grant, "result")
    # Authorization may have changed while the marker was running.
    permissions.verify(grant, recheck)
    events.emit("developer", "marker_finished")
    receipt = dict(scope, phase="finish", exitCode=0)
    emit("Local developer result " + json.dumps(receipt) +
         ". If this matches the request and succeeded, reply only with one JSON object "
         "containing the same project, task and correlation plus action equal to "
         "acknowledged. No other fields or markdown.")
    if read() != dict(scope, action="acknowledged"):
        raise ValueError("invalid receipt")
    permissions.verify(grant, recheck)
    events.emit("orchestrator", "acknowledged")
    history.advance(grant, "confirmed")


def main():
    with bound() as recheck, journal() as history:
        grant = replace(DEMO, task_id="task_" + secrets.token_hex(6),
                        correlation_id="corr_" + secrets.token_hex(12))
        deadline = time.monotonic() + 300
        exchange(grant, recheck, MarkerPermissions([(grant, recheck)]), history,
                 lambda: receive(deadline), lambda text: print(text, flush=True))
        print("PASS guided relay, exact request, local marker exit 0 and matching receipt")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, IndexError,
            subprocess.SubprocessError, KeyboardInterrupt):
        sys.exit("STOP incomplete relay. No retry. Run python3 -m scripts.review_marker status.")
