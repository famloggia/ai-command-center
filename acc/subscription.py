"""One ephemeral structured exchange through ChatGPT-authenticated Codex."""
import json
import os
import shutil
import subprocess
import tempfile
import time
from collections import deque
from contextlib import contextmanager
from pathlib import Path

from acc.codex_probe import Wire
from acc.costs import included
from acc.current_session import require
from acc.usage import FIELDS, counts
from contracts.v1 import unique_fields

SCHEMA = dict(type="object", additionalProperties=False,
              required=["project", "task", "correlation", "action"],
              properties={k: {"type": "string"} for k in
                          ("project", "task", "correlation", "action")})


class Endpoint:
    def __init__(self, wire, authorize):
        self.authorize = authorize
        self.wire = wire
        self.seq = 0
        self.deadline = time.monotonic() + 120
        self.calls = 0
        self.thread = None
        self.usage = {}
        self.pending = deque()
        self.seen = set()
        self.failed = False

    def receive(self):
        message = self.wire.receive(self.deadline)
        require(not ("method" in message and "id" in message))
        require(message.get("method") != "error")
        return message

    def next_event(self):
        return self.pending.popleft() if self.pending else self.receive()

    def rpc(self, method, **params):
        self.seq += 1
        self.wire.send(dict(id=self.seq, method=method, params=params))
        while True:
            msg = self.receive()
            if "id" in msg:
                require(type(msg["id"]) is int and msg["id"] == self.seq)
                return msg["result"]
            if method == "turn/start" and msg.get("method") == "thread/tokenUsage/updated":
                require(len(self.pending) < 32)
                self.pending.append(msg)
            elif msg.get("method") in ("item/started", "item/completed", "turn/completed"):
                require(method == "turn/start" and len(self.pending) < 32)
                self.pending.append(msg)

    def gate(self):
        account = self.rpc("account/read", refreshToken=False)
        usage = self.rpc("account/rateLimits/read")
        included(account, usage)
        self.authorize(account)

    def open(self):
        self.rpc("initialize", clientInfo=dict(name="acc_exchange", version="1"))
        self.wire.send(dict(method="initialized"))
        self.gate()
        result = self.rpc("thread/start", cwd=self.wire.root, ephemeral=True,
                          modelProvider="openai", sandbox="read-only",
                          approvalPolicy="on-request",
                          baseInstructions="Return only the requested JSON. Never use tools.")
        thread = result["thread"]
        require(result["modelProvider"] == "openai" and thread["ephemeral"] is True)
        require(Path(result["cwd"]).resolve() == Path(self.wire.root).resolve())
        require(result["sandbox"]["type"] == "readOnly"
                and result["sandbox"].get("networkAccess") is False)
        require(isinstance(thread["id"], str) and thread["id"])
        self.thread = thread["id"]

    def _start(self, prompt, schema):
        require(self.thread and self.calls < 2)
        self.calls += 1
        self.gate()
        result = self.rpc("turn/start", threadId=self.thread, outputSchema=schema,
                          input=[dict(type="text", text=prompt)],
                          sandboxPolicy=dict(type="readOnly", networkAccess=False))
        turn = result["turn"]["id"]
        require(isinstance(turn, str) and turn and turn not in self.seen)
        self.seen.add(turn)
        return turn

    def interrupt_probe(self):
        require(self.calls == 0 and self.thread != os.getenv("CODEX_THREAD_ID"))
        turn = self._start("Return a synthetic example of a marker request.", SCHEMA)
        require(not any(m["method"] == "turn/completed" for m in self.pending))
        self.calls = 2  # Retire this endpoint even when termination is inconclusive.
        self.seq += 1
        self.wire.send(dict(id=self.seq, method="turn/interrupt",
                            params=dict(threadId=self.thread, turnId=turn)))
        ack = stopped = False
        while not (ack and stopped):
            msg = self.next_event()
            if "id" in msg:
                require(type(msg["id"]) is int and msg["id"] == self.seq
                        and msg.get("result") == {} and not ack)
                ack = True
            elif msg.get("method") == "turn/completed":
                data = msg["params"]
                final = data["turn"]
                require(not stopped and data["threadId"] == self.thread
                        and final["id"] == turn and final["status"] == "interrupted")
                stopped = True

    def ask(self, prompt, schema=SCHEMA):
        require(not self.failed)
        self.failed = True
        turn = self._start(prompt, schema)
        answer = None
        self.usage = {}
        while True:
            msg = self.next_event()
            require("id" not in msg)
            method = msg.get("method")
            if method == "thread/tokenUsage/updated":
                data = msg["params"]
                require(data["threadId"] == self.thread and data["turnId"] == turn)
                total = data["tokenUsage"].get("total")
                if total is None:
                    total = {}
                self.usage = dict(zip(FIELDS, counts(total)))
                continue
            if method not in ("item/started", "item/completed", "turn/completed"):
                continue
            data = msg["params"]
            require(data["threadId"] == self.thread)
            if method == "turn/completed":
                final = data["turn"]
                require(final["id"] == turn and final["status"] == "completed"
                        and not final.get("error") and answer is not None)
                require(not self.pending)
                self.gate()
                self.failed = False
                return answer
            item = data["item"]
            require(data["turnId"] == turn and item["type"] in
                    {"userMessage", "reasoning", "agentMessage"})
            if method == "item/completed" and item["type"] == "agentMessage":
                require(answer is None and len(item["text"]) <= 1024)
                answer = json.loads(item["text"], object_pairs_hook=unique_fields)
                require(type(answer) is dict)


@contextmanager
def endpoint(authorize):
    executable = shutil.which("codex")
    require(executable)
    env = {k: os.environ[k] for k in ("HOME", "PATH", "CODEX_HOME", "TMPDIR") if k in os.environ}
    args = [executable, "app-server", "--listen", "stdio://"]
    for flag in ("apps", "plugins", "multi_agent", "multi_agent_v2", "shell_tool"):
        args.extend(["--disable", flag])
    for setting in ('web_search="disabled"', 'forced_login_method="chatgpt"',
                    'model_provider="openai"', 'mcp_servers={}'):
        args.extend(["-c", setting])
    with tempfile.TemporaryDirectory() as root:
        with subprocess.Popen(args, cwd=root, env=env, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
            try:
                client = Endpoint(Wire(process, root), authorize)
                client.open()
                yield client
            finally:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
