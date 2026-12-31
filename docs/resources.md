# ACC-021 · Local worker resources

Run `python3 -m acc.portfolio --demo --check --resources` from the checkout.
The portfolio worker prints a single JSON snapshot to standard error.
Normal startup output stays on standard output. The same flag works when
serving the portfolio. It is off by default. Keep the sample private.
There is no background polling, HTTP exposure or history write.

| Field | Interpretation |
| --- | --- |
| observed | UTC timestamp at the start of sampling |
| active_processes | One live worker or zero after it exits, scoped to this sample |
| cpu_percent | Worker CPU reported by the OS via ps, possibly above 100 on multiple cores |
| rss_bytes | Resident memory from ps converted from KiB to bytes |
| disk_total_bytes, disk_free_bytes | Capacity and free space on the checkout filesystem, shared with other users of that volume |
| unavailable | Missing fields, also returned as JSON null. Measured zero remains zero. |

The collector accepts the current process or a child handle from a trusted
launcher. No command line accepts a PID. Only numeric columns for the one
selected process are requested. Child ownership and exit are checked.
IDs, commands, account details and paths are excluded from the result.
A missing ps executable, timeout, denied access or malformed reading leaves
affected counters unavailable. Never elevate privileges to fill gaps.
This is a worker snapshot. It excludes unrelated processes and descendants.
Disk capacity cannot establish worker I/O or the size of project files.

## Repeat the overhead check

Run `python3 -m scripts.check_resources` on macOS with Python 3.9+.
It initializes one disposable local bridge over standard input, sends
no task, measures 30 snapshots, closes the bridge and checks that activity
returns to zero. Output contains sample count, median, nearest-rank 95th
percentile and maximum elapsed milliseconds. Timing includes the ps child
and disk lookup, excludes bridge startup and shutdown, and depends on host
load. An incomplete run exits with an error. No fixed latency guarantee.

Run `python3 -m unittest discover -s tests -p test_resources.py -v` for
controlled permission failures, missing counters, exit races, timing math
and the startup option. No network, provider login or model turn is needed.
