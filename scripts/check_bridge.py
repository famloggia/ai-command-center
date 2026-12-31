"""Local stdio client exercising a real fixed Codex command without inference."""
import json
import subprocess
import sys

from acc.bridge import DEMO, VERSION, arguments


def main():
    requests = [
        dict(method="initialize", id=1, params=dict(protocolVersion=VERSION, capabilities={},
                                                   clientInfo=dict(name="acc-check", version="1"))),
        dict(method="notifications/initialized"),
        dict(method="tools/list", id=2),
        dict(method="tools/call", id=3, params=dict(name="acc_probe", arguments=arguments(DEMO))),
    ]
    frames = "".join(json.dumps(dict(r, jsonrpc="2.0")) + "\n" for r in requests)
    run = subprocess.run([sys.executable, "-m", "acc.bridge"], input=frames, capture_output=True,
                         timeout=30, text=True, check=True)
    init, listing, reply = [json.loads(line) for line in run.stdout.splitlines()]
    result = reply["result"]
    if ([init["id"], listing["id"], reply["id"]] != [1, 2, 3]
            or init["result"]["protocolVersion"] != VERSION
            or listing["result"]["tools"][0]["name"] != "acc_probe"
            or result["isError"] or json.loads(result["content"][0]["text"]) !=
            dict(arguments(DEMO), phase="finish", exitCode=0)):
        sys.exit("Local handoff unverified")
    print("PASS local MCP client -> Codex command -> correlated result, exit 0. No ChatGPT turn.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError):
        sys.exit("Local handoff incomplete")
