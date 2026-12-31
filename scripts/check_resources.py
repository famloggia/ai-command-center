"""Measure sampling latency on one disposable idle bridge without dispatch."""
import json
import math
import select
import statistics
import subprocess
import sys
import time

from acc.bridge import VERSION
from acc.resources import sample


def benchmark(worker, count=30):
    elapsed = []
    for _ in range(count):
        start = time.perf_counter_ns()
        row = sample(worker)
        elapsed.append((time.perf_counter_ns() - start) / 1_000_000)
        if row["active_processes"] != 1 or row["unavailable"]:
            raise RuntimeError("incomplete sample")
    return dict(samples=count, median_ms=round(statistics.median(elapsed), 3),
                p95_ms=round(sorted(elapsed)[math.ceil(count * .95) - 1], 3),
                max_ms=round(max(elapsed), 3))


def main():
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    with subprocess.Popen([sys.executable, "-m", "acc.bridge"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as worker:
        try:
            init = dict(jsonrpc="2.0", id=1, method="initialize",
                        params=dict(protocolVersion=VERSION, capabilities={},
                                    clientInfo=dict(name="acc-sample", version="1")))
            worker.stdin.write((json.dumps(init) + "\n").encode())
            worker.stdin.flush()
            if not select.select([worker.stdout], [], [], 5)[0]:
                raise TimeoutError
            reply = json.loads(worker.stdout.readline(4096))
            if reply["id"] != 1 or reply["result"]["protocolVersion"] != VERSION:
                raise RuntimeError("bridge unavailable")
            result = benchmark(worker)
            worker.stdin.close()
            if worker.wait(timeout=5) or sample(worker)["active_processes"] != 0:
                raise RuntimeError("worker shutdown unverified")
        finally:
            if worker.poll() is None:
                worker.kill()
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError):
        sys.exit("STOP resource benchmark incomplete")
