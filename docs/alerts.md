# ACC-024 · Local telemetry alerts

Open **Consumi** as described in the [dashboard guide](dashboard.md).
Alerts follow the selected project, session and UTC period. They stay in
the browser. They do not send messages, interrupt work, authorize usage or
calculate remaining quota. There is no background polling.

## Reading the signals

- A missing receipt is different from a measured zero. The dashboard flags
  missing or incomplete input and output and counts undated exclusions.
  If measurements exist but none are from today or yesterday UTC, check
  the last activity. An idle project can legitimately show this warning.
- A spike means today's measured input plus output is at least twice the
  positive median of at least three prior days with complete counters
  in the selected window. Cache and estimates are excluded. This is a
  comparison of recorded usage, independent of price or entitlement.
- With --dashboard-resources, the portfolio process reports CPU, resident
  memory, activity and free space on the checkout volume. Initial local
  warning thresholds are CPU at least 90%, RSS at least 512 MiB and free
  space at most 10%. These are advisory choices for one worker. CPU can
  exceed 100% on multiple cores. This is not a host-wide load diagnosis.
- Missing measurements and invalid timestamps are explicit. At 60 seconds
  the resource warning switches to stale even while the page stays open.
  Select **Aggiorna** to refresh. Existing values retain their timestamp.
  Disabled sampling makes no resource claim. Demo readings are synthetic.

## Reproduce

Run `python3 -m unittest discover -s tests -p test_alerts.py -v` for the
thresholds, missing and stale readings, scoped totals, archived data,
large integers and deliberately mismatched measurements.

Run `python3 -m scripts.check_alerts` for a local read-only comparison.
It checks the same numeric ps output used by the sampler, process identity,
UTC bounds and filesystem counters against statvfs before and after the
sample. A busy filesystem may yield an inconclusive comparison. The check
then independently reads daily receipt and archive counters in the local
journal and compares the last 30 UTC days with the dashboard. Run when
writers are idle. A mismatch stops the check. No dated receipts yields
UNAVAILABLE for usage, leaving provider validation open. This comparison
cannot check invoices or confirm delivery of live provider notifications.
The command prints only outcomes and starts no provider request.
