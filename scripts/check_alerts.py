"""Read-only comparison with OS measurements and dated local receipts."""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from acc import resources
from acc.bridge import DEMO
from acc.dashboard import dashboard
from acc.journal import journal
from acc.rollup import exists
from acc.usage import SOURCE, scope


def require(condition):
    if not condition:
        raise ValueError("metric mismatch")


def verify_worker():
    # Capture the exact source line so changes between two ps runs cannot skew the check.
    run = subprocess.run
    raw = []

    def observe(*args, **kwargs):
        result = run(*args, **kwargs)
        raw.append(result.stdout)
        return result

    volume = Path(resources.__file__).resolve().parent
    before = os.statvfs(volume)
    start = datetime.now(timezone.utc)
    with patch("acc.resources.subprocess.run", side_effect=observe):
        row = resources.sample()
    end = datetime.now(timezone.utc)
    after = os.statvfs(volume)
    line, = raw
    pid, parent, cpu, rss = line.split()
    require(int(pid) == os.getpid() and int(parent) == os.getppid())
    require(row["active_processes"] == 1 and not row["unavailable"])
    require(row["cpu_percent"] == float(cpu) and row["rss_bytes"] == int(rss) * 1024)
    require(start.replace(microsecond=start.microsecond // 1000 * 1000)
            <= datetime.fromisoformat(row["observed"]) <= end)
    require(row["disk_total_bytes"] == after.f_blocks * after.f_frsize)
    bounds = [s.f_bavail * s.f_frsize for s in (before, after)]
    require(min(bounds) <= row["disk_free_bytes"] <= max(bounds))


def verify_usage(home=None):
    now = datetime.now(timezone.utc)
    page = dashboard(False, period="30", home=home, now=now)
    expected = {r["day"]: [0, [0]*4, [0]*4] for r in page["trend"]}
    keys = scope(DEMO.session)
    try:
        with journal(home, readonly=True) as history:
            db = history.db
            db.execute("BEGIN")
            if exists(db, "token_dates_v1"):
                for day, *values in db.execute("""SELECT day,input_count,output_count,cached,writes
                        FROM token_dates_v1 JOIN token_receipts_v1 USING(source,receipt)
                        WHERE source=? AND project=? AND channel=? AND unit='tokens'""", (SOURCE, *keys)):
                    if day in expected:
                        item = expected[day]
                        item[0] += 1
                        for i, value in enumerate(values):
                            if value is not None:
                                item[1][i] += 1
                                item[2][i] += value
            if exists(db, "telemetry_daily_v1"):
                for day, payload in db.execute("""SELECT day,counters FROM telemetry_daily_v1
                        WHERE project=? AND channel=?""", keys):
                    if day in expected:
                        data = json.loads(payload)
                        item = expected[day]
                        item[0] += data[0]
                        for i in range(4):
                            item[1][i] += data[2+i]
                            item[2][i] += data[6+i]
    except FileNotFoundError:
        require(page["measured"]["count"] == 0)
        return False

    def compare(row, count, known, sums):
        require(row["count"] == count)
        require(row["metrics"] == [dict(known=k, subtotal=str(v) if k else None)
                                    for k, v in zip(known, sums)])
        complete = count and known[0] == known[1] == count
        require(row["total"] == (str(sums[0] + sums[1]) if complete else None))

    for row in page["trend"]:
        compare(row, *expected[row["day"]])
    count = sum(item[0] for item in expected.values())
    compare(page["measured"], count, *[[sum(item[j][i] for item in expected.values())
                                        for i in range(4)] for j in (1, 2)])
    return count > 0


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        verify_worker()
        print("PASS worker CPU, RSS, active state, UTC and filesystem counters")
        print("PASS dated local counters" if verify_usage() else
              "UNAVAILABLE no dated local receipts in window")
    except (OSError, ValueError, RuntimeError, TypeError, IndexError, KeyError, subprocess.SubprocessError):
        sys.exit("STOP source validation incomplete")
