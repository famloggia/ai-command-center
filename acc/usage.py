"""Private, local accounting for finalized Codex thread totals."""
import json
import sys

from acc.adapter import Session, check_id
from acc.journal import digest, journal

SOURCE = "codex.thread.total"
FIELDS = ("inputTokens", "outputTokens", "cachedInputTokens", "cacheWriteInputTokens")


def counts(total):
    if type(total) is not dict:
        raise ValueError("invalid token breakdown")
    values = tuple(total.get(key) for key in FIELDS)
    if any(v is not None and (type(v) is not int or not 0 <= v < 2**63) for v in values):
        raise ValueError("invalid token count")
    return values


def scope(session):
    if not isinstance(session, Session):
        raise ValueError("invalid usage scope")
    project = session.project_id
    return digest(project), digest(project, session.session_id, session.agent_id)


def record(history, session, thread, total):
    """Call once at completion, never sum intermediate cumulative notifications."""
    if type(thread) is not str or not thread.strip() or len(thread) > 256:
        raise ValueError("invalid receipt")
    values = counts(total)
    project, channel = scope(session)
    key = (SOURCE, digest(SOURCE, thread))
    db = history.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS token_receipts_v1(
            source TEXT NOT NULL, receipt BLOB NOT NULL,
            project BLOB NOT NULL, channel BLOB NOT NULL,
            unit TEXT NOT NULL CHECK(unit='tokens'),
            input_count INTEGER, output_count INTEGER, cached INTEGER, writes INTEGER,
            PRIMARY KEY(source,receipt))""")
        db.execute("""CREATE INDEX IF NOT EXISTS token_scope_v1
                      ON token_receipts_v1(project,channel)""")
        prior = db.execute("""SELECT project,channel,input_count,output_count,cached,writes
            FROM token_receipts_v1 WHERE source=? AND receipt=?""", key).fetchone()
        if prior is not None:
            if prior != (project, channel, *values):
                raise ValueError("conflicting receipt")
            return False
        db.execute("""CREATE TABLE IF NOT EXISTS token_dates_v1(
            source TEXT NOT NULL, receipt BLOB NOT NULL,
            day TEXT NOT NULL DEFAULT CURRENT_DATE, PRIMARY KEY(source,receipt))""")
        db.execute("INSERT INTO token_dates_v1(source,receipt) VALUES(?,?)", key)
        db.execute("INSERT INTO token_receipts_v1 VALUES(?,?,?,?,'tokens',?,?,?,?)",
                   (*key, project, channel, *values))
        return True


def summary(history, project, session=None):
    """Rebuild from receipts. Python integers avoid overflow across receipts."""
    check_id(project, "project")
    params = [SOURCE, digest(project)]
    sql = """SELECT input_count,output_count,cached,writes FROM token_receipts_v1
             WHERE source=? AND project=?"""
    if session is not None:
        owner, channel = scope(session)
        if owner != params[1]:
            raise ValueError("foreign session")
        sql += " AND channel=?"
        params.append(channel)
    metrics = {k: dict(known=0, subtotal=None, total=None, status="unavailable") for k in FIELDS}
    size = 0
    if history.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                          "AND name='token_receipts_v1'").fetchone():
        for row in history.db.execute(sql, params):
            size += 1
            for metric, value in zip(metrics.values(), row):
                if value is not None:
                    metric["known"] += 1
                    metric["subtotal"] = (metric["subtotal"] or 0) + value
    for metric in metrics.values():
        if size and metric["known"] == size:
            metric.update(total=metric["subtotal"], status="complete")
        elif metric["known"]:
            metric["status"] = "incomplete"
    return dict(source=SOURCE, unit="tokens", receipts=size, metrics=metrics)


if __name__ == "__main__":
    from acc.bridge import DEMO
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        with journal(readonly=True) as history:
            print(json.dumps(summary(history, DEMO.session.project_id), indent=2))
    except (OSError, ValueError, RuntimeError):
        sys.exit("Usage history unavailable")
