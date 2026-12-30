"""Read Codex capabilities without creating a thread or reporting account data."""
import json
import subprocess
import tempfile
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory() as directory:
        subprocess.run(["codex", "app-server", "generate-json-schema", "--out", directory],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for schema, methods in [
            ("ClientRequest", ["account/rateLimits/read", "turn/interrupt"]),
            ("ServerNotification", ["thread/tokenUsage/updated", "item/commandExecution/outputDelta"]),
        ]:
            contents = (Path(directory) / (schema + ".json")).read_text()
            for method in methods:
                if json.dumps(method) not in contents:
                    raise SystemExit("Missing protocol declaration: " + method)
                print("Declared:", method)

    with subprocess.Popen(["codex", "app-server", "--listen", "stdio://"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as server:
        try:
            def send(method, **fields):
                server.stdin.write(json.dumps(dict(method=method, **fields)) + "\n")
                server.stdin.flush()

            def receive(request_id):
                for line in server.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == request_id and "method" not in reply:
                        if "error" in reply:
                            break
                        return reply["result"]
                raise SystemExit("Provider check unavailable")

            send("initialize", id=1, params={"clientInfo": {"name": "acc_check", "version": "0.1"}})
            receive(1)
            send("initialized")
            send("account/rateLimits/read", id=2)
            limits = receive(2)["rateLimits"]
            if not any(isinstance((limits.get(key) or {}).get("usedPercent"), (int, float))
                       for key in ("primary", "secondary")):
                raise SystemExit("No usage window available")
            print("Usage window readable. Cost and concurrency unverified.")
        finally:
            server.terminate()


if __name__ == "__main__":
    import signal
    def timeout(*_):
        raise SystemExit("Provider check timed out")

    signal.signal(signal.SIGALRM, timeout)
    signal.alarm(25)
    main()
