import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock, patch

from acc.resources import sample
from scripts.check_resources import benchmark


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.worker = Mock(spec=subprocess.Popen)
        self.worker.pid = 123
        self.worker.poll.return_value = None
        self.ps = self.start("acc.resources.subprocess.run")
        self.ps.return_value.stdout = f"123 {os.getpid()} 125.5 32".encode()
        self.disk = self.start("acc.resources.shutil.disk_usage")
        self.disk.return_value = Mock(total=1024, free=0)

    def start(self, name):
        p = patch(name)
        self.addCleanup(p.stop)
        return p.start()

    def test_scoped_sample_and_units(self):
        data = sample(self.worker)
        self.assertEqual(self.ps.call_args.args[0],
                         ["/bin/ps", "-p", "123", "-o", "pid=,ppid=,pcpu=,rss="])
        self.assertEqual(self.ps.call_args.kwargs["timeout"], 1)
        self.assertEqual(datetime.fromisoformat(data.pop("observed")).tzinfo, timezone.utc)
        self.assertEqual(data, dict(cpu_percent=125.5, rss_bytes=32768, active_processes=1,
                                    disk_total_bytes=1024, disk_free_bytes=0, unavailable=[]))

    def test_denial_and_timeout_preserve_other_metrics(self):
        for error in (PermissionError("private"), subprocess.TimeoutExpired("private", 1)):
            self.ps.side_effect = error
            data = sample(self.worker)
            self.assertEqual(data["unavailable"], ["cpu_percent", "rss_bytes"])
            self.assertEqual(data["disk_free_bytes"], 0)
            self.assertNotIn("private", str(data))

    def test_disk_unavailable_preserves_worker(self):
        self.disk.side_effect = OSError("private")
        data = sample(self.worker)
        self.assertEqual(data["unavailable"], ["disk_total_bytes", "disk_free_bytes"])
        self.assertEqual(data["rss_bytes"], 32768)

    def test_partial_or_malformed_counters(self):
        for raw in ("nan", "-1", "inf", "?"):
            self.ps.return_value.stdout = f"123 {os.getpid()} {raw} 4".encode()
            self.assertEqual(sample(self.worker)["unavailable"], ["cpu_percent"])
        self.ps.return_value.stdout = f"123 {os.getpid()} 0 -".encode()
        data = sample(self.worker)
        self.assertEqual(data["cpu_percent"], 0)
        self.assertEqual(data["unavailable"], ["rss_bytes"])

    def test_foreign_or_multiple_rows_discarded(self):
        for raw in (b"123 0 1 4", b"42 0 1 4", b"123 0 1 4\n23 1 2 3", b""):
            self.ps.return_value.stdout = raw
            data = sample(self.worker)
            self.assertIsNone(data["rss_bytes"])
            self.assertIsNone(data["cpu_percent"])

    def test_no_external_process_selection(self):
        with self.assertRaises(TypeError):
            sample(123)
        self.worker.poll.return_value = 0
        self.assertEqual(sample(self.worker)["active_processes"], 0)
        self.ps.assert_not_called()

    def test_exit_during_sample(self):
        self.worker.poll.side_effect = [None, 1]
        data = sample(self.worker)
        self.assertEqual(data["active_processes"], 0)
        self.assertEqual(data["unavailable"], ["cpu_percent", "rss_bytes"])

    def test_unknown_activity(self):
        self.worker.poll.side_effect = PermissionError
        data = sample(self.worker)
        self.assertIn("active_processes", data["unavailable"])
        self.ps.assert_not_called()

    def test_overhead_summary_and_incomplete_run(self):
        with patch("scripts.check_resources.time.perf_counter_ns",
                   side_effect=[0, 1000000, 2000000, 5000000, 6000000, 8000000]):
            self.assertEqual(benchmark(self.worker, 3),
                             dict(samples=3, median_ms=2, p95_ms=3, max_ms=3))
        self.ps.side_effect = PermissionError
        with self.assertRaises(RuntimeError):
            benchmark(self.worker, 1)


class StartupResourceTests(unittest.TestCase):
    def test_opt_in_only_and_no_pid_argument(self):
        def run(*options):
            return subprocess.run([sys.executable, "-m", "acc.portfolio", "--demo", "--check",
                                   *options], capture_output=True, timeout=6, text=True)
        default = run()
        self.assertEqual(default.returncode, 0)
        self.assertEqual(default.stderr, "")
        measured = run("--resources")
        self.assertEqual(measured.stdout, default.stdout)
        self.assertEqual(json.loads(measured.stderr)["active_processes"], 1)
        self.assertEqual(run("--resources", "--pid", "123").returncode, 2)
