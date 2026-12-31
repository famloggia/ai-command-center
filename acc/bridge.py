"""Private MCP stdio pilot. Only the launching process owns the channel."""
import json
import sys
from dataclasses import asdict

from acc.adapter import Attempt, Operation, Session
from acc.codex_probe import CodexProbe, ProbeError, local_server
from contracts.v1 import unique_fields

VERSION = "2025-06-18"
DEMO = Attempt(Session("project_demo", "agent_demo", "session_demo"),
               "issue_demo", "task_demo", "corr_demo")


def execute(grant, observe=None):
    with local_server() as wire:
        adapter = CodexProbe(wire, grant, observe=observe)
        adapter.open(grant.session)
        adapter.start(Operation.EXECUTE, grant)
        terminal = adapter.poll(grant)
        adapter.close()
        return terminal, adapter.exit_code


def arguments(grant):
    fields = asdict(grant)
    fields.update(fields.pop("session"))
    return fields


def content(text, failed):
    return dict(content=[dict(type="text", text=text)], isError=failed)


class Bridge:
    def __init__(self, grant: Attempt, dispatch=execute):
        self._grant = grant
        self._dispatch = dispatch
        self._state = "new"
        self._used = False

    def handoff(self, params):
        if (self._used or type(params) is not dict or set(params) != {"name", "arguments"}
                or params.get("name") != "acc_probe"
                or params.get("arguments") != arguments(self._grant)):
            return content("Scope denied or grant consumed", True)
        self._used = True
        try:
            event, code = self._dispatch(self._grant)
            if (event.attempt != self._grant or event.simulated is not False
                    or type(code) is not int or event.phase != ("finish" if code == 0 else "fail")):
                return content("Unverified result", True)
            result = dict(arguments(self._grant), phase=event.phase, exitCode=code)
            return content(json.dumps(result), code != 0)
        except (ProbeError, OSError, ValueError, TypeError, KeyError, AttributeError):
            return content("Provider disconnected or invalid response", True)

    def request(self, message):
        if not isinstance(message, dict):
            message = {}
        key = message.get("id")
        valid = type(key) in (str, int)
        reply = dict(jsonrpc="2.0", id=key if valid else None)
        method = message.get("method")
        params = message.get("params", {})
        if message.get("jsonrpc") != "2.0" or not isinstance(method, str) or not isinstance(params, dict):
            return dict(reply, error=dict(code=-32600, message="Invalid request"))
        if "id" not in message:
            if method == "notifications/initialized" and self._state == "starting":
                self._state = "ready"
            return None
        if not valid:
            return dict(reply, error=dict(code=-32600, message="Invalid id"))
        if method == "initialize" and self._state == "new" and params.get("protocolVersion"):
            self._state = "starting"
            result = dict(protocolVersion=VERSION, capabilities={"tools": {}},
                          serverInfo=dict(name="acc-local", version="0.1"))
        elif method == "ping":
            result = {}
        elif self._state != "ready":
            return dict(reply, error=dict(code=-32002, message="Not initialized"))
        elif method == "tools/list":
            fields = arguments(self._grant)
            schema = dict(type="object", required=list(fields), additionalProperties=False,
                          properties={k: dict(type="string", enum=[v]) for k, v in fields.items()})
            result = dict(tools=[dict(name="acc_probe", inputSchema=schema,
                                      description="Run one fixed local Codex marker command")])
        elif method == "tools/call":
            result = self.handoff(params)
        else:
            return dict(reply, error=dict(code=-32601, message="Unknown method"))
        return dict(reply, result=result)


def serve(source, sink):
    bridge = Bridge(DEMO)
    while True:
        line = source.readline(16385)
        if not line:
            return
        if len(line) > 16384:
            raise ValueError("message too large")
        try:
            reply = bridge.request(json.loads(line, object_pairs_hook=unique_fields))
        except (ValueError, RecursionError):
            reply = dict(jsonrpc="2.0", id=None, error=dict(code=-32700, message="Parse error"))
        if reply is not None:
            sink.write(json.dumps(reply) + "\n")
            sink.flush()


if __name__ == "__main__":
    try:
        serve(sys.stdin.buffer, sys.stdout)
    except (OSError, ValueError):
        sys.exit("Local bridge disconnected or invalid frame.")
