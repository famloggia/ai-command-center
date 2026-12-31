"""One private snapshot of the current worker or a child owned by its launcher."""
import math
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def _process(pid, child):
    # Restrict selection and columns at the source. Never request command lines.
    result = subprocess.run(
        ["/bin/ps", "-p", str(pid), "-o", "pid=,ppid=,pcpu=,rss="],
        env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, timeout=1, check=True)
    found, parent, cpu, rss = result.stdout.split()
    if int(found) != pid or (child and int(parent) != os.getpid()):
        raise ValueError("worker changed")
    try:
        percent = float(cpu)
        if not math.isfinite(percent) or percent < 0:
            percent = None
    except ValueError:
        percent = None
    return percent, int(rss) * 1024 if rss.isdigit() else None


def sample(worker=None):
    """Report one worker. Null metrics stay distinct from observed zero."""
    if worker is not None and not isinstance(worker, subprocess.Popen):
        raise TypeError("expected a managed child")
    data = dict(observed=datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                active_processes=None, cpu_percent=None, rss_bytes=None,
                disk_total_bytes=None, disk_free_bytes=None)
    try:
        disk = shutil.disk_usage(Path(__file__).resolve().parent)
        data.update(disk_total_bytes=disk.total, disk_free_bytes=disk.free)
    except OSError:
        pass

    try:
        if worker is not None and worker.poll() is not None:
            data["active_processes"] = 0
        else:
            data["active_processes"] = 1
            pid = os.getpid() if worker is None else worker.pid
            if type(pid) is not int or pid <= 0:
                raise ValueError("invalid worker")
            cpu, rss = _process(pid, worker is not None)
            data.update(cpu_percent=cpu, rss_bytes=rss)
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    if worker is not None:
        try:
            if worker.poll() is not None:
                data.update(active_processes=0, cpu_percent=None, rss_bytes=None)
        except OSError:
            data.update(active_processes=None, cpu_percent=None, rss_bytes=None)
    data["unavailable"] = [key for key, value in data.items() if value is None]
    return data
