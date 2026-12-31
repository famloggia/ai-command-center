"""One fixed synthetic command per isolated Codex app-server connection."""
import base64
import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager

from acc.adapter import Attempt, Event, Operation, Session, State, UnsupportedOperation


class ProbeError(RuntimeError):
    pass


@contextmanager
def local_server():
    executable = shutil.which("codex")
    if not executable:
        raise ProbeError("Codex unavailable")
    with tempfile.TemporaryDirectory() as root:
        env = dict(HOME=root, CODEX_HOME=root, PATH="/usr/bin:/bin", TMPDIR=root)
        with subprocess.Popen([executable, "app-server", "--listen", "stdio://"],
                              env=env, cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as process:
            try:
                yield Wire(process, root)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()


class Wire:
    def __init__(self, process, root):
        self.process = process
        self.root = root
        self.buffer = b""

    def send(self, message):
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()

    def receive(self, deadline):
        while b"\n" not in self.buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([self.process.stdout], [], [], remaining)[0]:
                raise ProbeError("Codex timeout")
            chunk = os.read(self.process.stdout.fileno(), 8192)
            if not chunk or len(self.buffer) + len(chunk) > 65536:
                raise ProbeError("Codex disconnected or oversized response")
            self.buffer += chunk
        line, self.buffer = self.buffer.split(b"\n", 1)
        message = json.loads(line)
        if not isinstance(message, dict) or "error" in message:
            raise ProbeError("Codex rejected request")
        return message


class CodexProbe:
    """A trusted caller grants one attempt and selects a fixed fixture."""
    capabilities = frozenset({Operation.EXECUTE, Operation.CANCEL})

    def __init__(self, wire, grant: Attempt, *, slow=False, observe=None):
        if not isinstance(grant, Attempt):
            raise ValueError("attempt required")
        self._wire = wire
        self._grant = grant
        self._slow = slow
        self._observe = observe
        self._state = State.NEW
        self.exit_code = None
        self._used = False

    @property
    def state(self):
        return self._state

    def _check(self, expected, attempt):
        if self.state != expected or attempt != self._grant:
            raise ProbeError("out of scope or invalid lifecycle")

    def open(self, session):
        self._check(State.NEW, self._grant)
        if session != self._grant.session:
            raise ProbeError("wrong session")
        self._wire.send(dict(id=1, method="initialize", params={
            "clientInfo": {"name": "acc_probe", "version": "1"}}))
        deadline = time.monotonic() + 10
        while True:
            msg = self._wire.receive(deadline)
            if msg.get("id") == 1 and isinstance(msg.get("result"), dict):
                break
        self._wire.send(dict(method="initialized"))
        self._state = State.READY

    def start(self, operation, attempt):
        if operation is not Operation.EXECUTE:
            raise UnsupportedOperation("fixed command only")
        self._check(State.READY, attempt)
        if self._used:
            raise ProbeError("grant consumed")
        self._used = True
        fixture = "print('acc-ready', flush=True)"
        if self._slow:
            fixture += "; import time; time.sleep(5)"
        self._deadline = time.monotonic() + 12
        self._wire.send(dict(id=2, method="command/exec", params=dict(
            command=[sys.executable, "-I", "-S", "-c", fixture], cwd=self._wire.root,
            processId=attempt.correlation_id, streamStdoutStderr=True,
            sandboxPolicy=dict(type="readOnly", networkAccess=False),
            timeoutMs=8000, outputBytesCap=512)))
        output = b""
        while True:
            msg = self._wire.receive(self._deadline)
            if msg.get("id") == 2:
                raise ProbeError("missing start marker")
            if msg.get("method") != "command/exec/outputDelta":
                continue
            data = msg["params"]
            if (self._observe and data["processId"] == attempt.correlation_id
                    and data["stream"] == "stderr"):
                self._observe("stderr", None)
            if data["processId"] != attempt.correlation_id or data["stream"] != "stdout":
                raise ProbeError("unexpected stream")
            output += base64.b64decode(data["deltaBase64"], validate=True)
            if not b"acc-ready\n".startswith(output):
                raise ProbeError("unexpected marker")
            if output == b"acc-ready\n":
                if self._observe:
                    self._observe("start", "marker")
                    self._observe("stdout", output.decode().rstrip())
                self._state = State.RUNNING
                return Event(attempt, "start", False)

    def poll(self, attempt):
        return self._finish(attempt, False)

    def cancel(self, attempt):
        return self._finish(attempt, True)

    def _finish(self, attempt, cancel):
        self._check(State.RUNNING, attempt)
        if cancel:
            self._wire.send(dict(id=3, method="command/exec/terminate",
                                 params=dict(processId=attempt.correlation_id)))
        ack = not cancel
        code = None
        while not ack or code is None:
            msg = self._wire.receive(self._deadline)
            if msg.get("method") == "command/exec/outputDelta":
                data = msg["params"]
                if data["processId"] != attempt.correlation_id or data["stream"] not in ("stdout", "stderr"):
                    raise ProbeError("unexpected stream")
                if self._observe:
                    self._observe(data["stream"], None)
            if msg.get("id") == 3 and msg.get("result") == {}:
                ack = True
            if msg.get("id") == 2:
                code = msg["result"]["exitCode"]
                if type(code) is not int:
                    raise ProbeError("missing exit status")
        if self._observe:
            self._observe("end", code)
        self.exit_code = code
        self._state = State.READY
        if cancel and code == 0:
            raise ProbeError("termination unconfirmed")
        return Event(attempt, "finish" if code == 0 else "fail", False)

    def close(self):
        self._check(State.READY, self._grant)
        self._state = State.CLOSED


def main():
    session = Session("project_demo", "agent_demo", "session_demo")
    for slow in (False, True):
        grant = Attempt(session, "issue_demo", "task_demo", "corr_stop" if slow else "corr_ok")
        with local_server() as wire:
            adapter = CodexProbe(wire, grant, slow=slow)
            adapter.open(session)
            start = adapter.start(Operation.EXECUTE, grant)
            end = adapter.cancel(grant) if slow else adapter.poll(grant)
            adapter.close()
            print(session.agent_id, grant.correlation_id, start.phase, end.phase,
                  "exit", adapter.exit_code)
            if end.phase != ("fail" if slow else "finish"):
                raise ProbeError("unexpected command outcome")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ProbeError, ValueError, KeyError, TypeError):
        sys.exit("Codex probe incomplete. Check CLI availability, protocol and sandbox.")
