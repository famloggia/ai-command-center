"""Read-only, daily UTC totals for the trusted relay or isolated demo data."""
from datetime import datetime, timedelta, timezone

from acc.alerts import WORKER_SECONDS, usage_alerts, worker_alerts
from acc.bridge import DEMO
from acc.console import CHANNELS, LOCAL
from acc.journal import journal
from acc.resources import sample
from acc.rollup import archived, Totals
from acc.usage import SOURCE, scope


def local(days, home):
    try:
        with journal(home, readonly=True) as history:
            db = history.db
            db.execute("BEGIN")
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "token_receipts_v1" not in tables:
                return [], 0, {}
            dated = "token_dates_v1" in tables
            join = " LEFT JOIN token_dates_v1 USING(source,receipt)" if dated else ""
            sql = ("SELECT " + ("day" if dated else "NULL") +
                   ",input_count,output_count,cached,writes FROM token_receipts_v1" + join +
                   " WHERE source=? AND project=? AND channel=? AND unit='tokens'")
            rows, undated = [], 0
            for day, *values in db.execute(sql, (SOURCE, *scope(DEMO.session))):
                if day is None:
                    undated += 1
                elif day in days:
                    if any(v is not None and (type(v) is not int or v < 0) for v in values):
                        raise ValueError("invalid counters")
                    rows.append((day, *LOCAL, "measured", *values))
            saved = {day: total for day, total in archived(db, *scope(DEMO.session)) if day in days}
            return rows, undated, saved
    except FileNotFoundError:
        return [], 0, {}


def examples(days):
    for i, day in enumerate(days):
        for j, (project, session) in enumerate(CHANNELS):
            if (i + j) % 9 == 0:
                continue
            base = (275, 420, 330, 510, 210, 170, 390)[(i + j) % 7] * (j + 2) + i * 19
            kind = "estimated" if j == 2 and i % 4 == 0 else "measured"
            yield (day, project, session, kind, base, base // 3 + (i % 3) * 90,
                   None if j == 2 else base // 4, 0 if j == 0 else None)


def aggregate(rows, saved=()):
    totals = Totals()
    for row in rows:
        totals.add(row[4:8])
    for prior in saved:
        totals.merge(prior)
    metrics = [dict(known=k, subtotal=str(v) if k else None)
               for k, v in zip(totals.known, totals.sums)]
    # A missing input or output prevents a complete total. Cache never adds tokens.
    complete = bool(totals.receipts) and all(m["known"] == totals.receipts for m in metrics[:2])
    total = sum(int(m["subtotal"]) for m in metrics[:2]) if complete else None
    return dict(count=totals.receipts, metrics=metrics, total=str(total) if complete else None)


def dashboard(demo, project="", session="", period="14", home=None, now=None, resources=False):
    channels = CHANNELS if demo else (LOCAL,)
    if (period not in ("7", "14", "30") or
            (project and project not in {p for p, _ in channels}) or
            (session and (project, session) not in channels)):
        raise ValueError("unknown filter")
    clock = now
    now = now or datetime.now(timezone.utc)
    days = [(now.date() - timedelta(days=i)).isoformat() for i in reversed(range(int(period)))]
    # Generate a stable demo across period changes.
    if demo:
        window = [(now.date() - timedelta(days=i)).isoformat() for i in reversed(range(30))]
        rows, undated, saved = examples(window), 0, {}
    else:
        rows, undated, saved = local(days, home)
    selected = [r for r in rows if r[0] in days and (not project or r[1] == project)
                and (not session or r[2] == session)]
    measured = [r for r in selected if r[3] == "measured"]
    trend = []
    for day in days:
        prior = [saved[day]] if day in saved else []
        trend.append(dict(day=day, **aggregate((r for r in measured if r[0] == day), prior)))
    if demo:
        worker = dict(observed=now.isoformat(), active_processes=1, cpu_percent=3.2,
                      rss_bytes=96 * 2**20, disk_total_bytes=512 * 2**30, disk_free_bytes=208 * 2**30)
    else:
        worker = sample() if resources else None
    totals = aggregate(measured, saved.values())
    return dict(demo=demo, channels=channels, worker=worker, undated=undated, trend=trend,
                measured=totals, estimated=aggregate(r for r in selected if r[3] == "estimated"),
                alerts=usage_alerts(totals, trend, undated),
                worker_alerts=worker_alerts(worker, clock or datetime.now(timezone.utc)),
                worker_seconds=WORKER_SECONDS)
