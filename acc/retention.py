"""Local relay only. Archive numeric UTC totals before dropping eligible detail."""
import csv
import hashlib
import json
import os
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from acc.bridge import DEMO
from acc.journal import digest
from acc.rollup import Totals, archived, day_key, exists
from acc.usage import FIELDS, SOURCE, fingerprint, scope

SESSION = DEMO.session
PROJECT, CHANNEL = scope(SESSION)
STREAM = (PROJECT, digest(SESSION.project_id, SESSION.session_id),
          digest(SESSION.project_id, SESSION.agent_id))


def _receipts(db):
    if exists(db, "token_dates_v1"):
        for receipt, day, *values in db.execute("""SELECT receipt,day,input_count,output_count,cached,writes
                FROM token_receipts_v1 JOIN token_dates_v1 USING(source,receipt)
                WHERE source=? AND project=? AND channel=? AND unit='tokens' ORDER BY receipt""",
                                               (SOURCE, PROJECT, CHANNEL)):
            yield receipt, day_key(day), values


def _streams(db):
    if not exists(db, "marker_events_v1"):
        return
    groups = defaultdict(list)
    for key, correlation, observed, phase in db.execute("""SELECT e.id,e.correlation,e.observed,m.phase
            FROM marker_events_v1 e LEFT JOIN markers m ON e.project=m.project
            AND e.correlation=m.correlation AND e.task=m.task
            WHERE e.project=? AND e.session=? AND e.agent=? ORDER BY e.id""", STREAM):
        stamp = datetime.fromisoformat(observed)
        if stamp.tzinfo != timezone.utc:
            raise ValueError("UTC required")
        groups[correlation].append((key, stamp.date().isoformat(), phase))
    yield from groups.items()


def _daily(db):
    result = defaultdict(Totals, archived(db, PROJECT, CHANNEL))
    for _, day, values in _receipts(db):
        result[day].add(values)
    for _, rows in _streams(db):
        for _, day, _ in rows:
            result[day].events += 1
    return result


def _plan(db, days):
    if type(days) is not int or not 1 <= days <= 36500:
        raise ValueError("invalid retention")
    cutoff = (datetime.now(timezone.utc).date() - timedelta(days=days - 1)).isoformat()
    receipts = [row for row in _receipts(db) if row[1] < cutoff]
    streams = [(corr, rows) for corr, rows in _streams(db)
               if all(day < cutoff and phase == "confirmed" for _, day, phase in rows)]
    revision = hashlib.sha256(repr((cutoff, days, receipts, streams)).encode()).hexdigest()[:20]
    return (dict(keep_days=days, before_utc=cutoff, receipts=len(receipts),
                 events=sum(len(rows) for _, rows in streams), revision=revision), receipts, streams)


def preview(history, days):
    with history.db as db:
        db.execute("BEGIN")
        return _plan(db, days)[0]


def compact(history, days, consent):
    """Revalidate the selected set under the write lock. No automatic cleanup."""
    with history.db as db:
        db.execute("BEGIN IMMEDIATE")
        plan, receipts, streams = _plan(db, days)
        if consent != "PURGE " + plan["revision"] or not (receipts or streams):
            raise PermissionError("missing, stale or empty approval")
        before = _daily(db)
        saved = defaultdict(Totals, archived(db, PROJECT, CHANNEL))
        changed = set()
        db.execute("""CREATE TABLE IF NOT EXISTS telemetry_daily_v1(
            project BLOB, channel BLOB, day TEXT, counters TEXT NOT NULL,
            PRIMARY KEY(project,channel,day))""")
        db.execute("""CREATE TABLE IF NOT EXISTS telemetry_seen_v1(
            source TEXT, receipt BLOB, signature BLOB NOT NULL, PRIMARY KEY(source,receipt))""")
        db.execute("""CREATE TABLE IF NOT EXISTS telemetry_streams_v1(
            project BLOB, correlation BLOB, last_id INTEGER UNIQUE NOT NULL,
            PRIMARY KEY(project,correlation))""")
        for receipt, day, values in receipts:
            changed.add(day)
            saved[day].add(values)
            db.execute("INSERT INTO telemetry_seen_v1 VALUES(?,?,?)",
                       (SOURCE, receipt, fingerprint(PROJECT, CHANNEL, values)))
            for table in ("token_dates_v1", "token_receipts_v1"):
                db.execute(f"DELETE FROM {table} WHERE source=? AND receipt=?", (SOURCE, receipt))
        for correlation, rows in streams:
            db.execute("INSERT INTO telemetry_streams_v1 VALUES(?,?,?)", (PROJECT, correlation, rows[-1][0]))
            for key, day, _ in rows:
                changed.add(day)
                saved[day].events += 1
                db.execute("DELETE FROM marker_events_v1 WHERE id=?", (key,))
        for day in changed:
            db.execute("INSERT OR REPLACE INTO telemetry_daily_v1 VALUES(?,?,?,?)",
                       (PROJECT, CHANNEL, day, saved[day].pack()))
        if _daily(db) != before:
            raise RuntimeError("aggregate verification failed")
        return plan


def export(history, destination):
    """Publish a new owner-only file with fixed columns and no identifiers."""
    parent = destination.parent
    info = parent.lstat()
    if (parent.is_symlink() or info.st_uid != os.geteuid() or info.st_mode & 0o077
            or destination.suffix not in (".json", ".csv")):
        raise ValueError("private destination required")
    with history.db as db:
        db.execute("BEGIN")
        daily = _daily(db)
    rows = []
    fields = ["utc_day", "events", "receipts"]
    for field in FIELDS:
        fields.extend((field, field + "_known"))
    for day, totals in sorted(daily.items()):
        row = dict(utc_day=day, events=totals.events, receipts=totals.receipts)
        for i, field in enumerate(FIELDS):
            row[field] = totals.sums[i] if totals.known[i] else None
            row[field + "_known"] = totals.known[i]
        rows.append(row)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        path = os.path.join(tmp, "daily")
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                       "w", encoding="utf-8", newline="") as out:
            if destination.suffix == ".json":
                json.dump(rows, out, indent=2)
            else:
                writer = csv.DictWriter(out, fieldnames=fields)
                writer.writeheader()
                writer.writerows(rows)
        os.link(path, destination)
    return len(rows)
