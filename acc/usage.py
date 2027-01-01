"""Private, local accounting for finalized Codex thread totals."""
import json
import sys

from acc.adapter import Session, check_id
from acc.journal import digest, journal
from acc.rollup import Totals, archived, exists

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


def fingerprint(project, channel, values):
    return digest(project.hex(), channel.hex(), json.dumps(list(values)))


def receipt_key(thread):
    if type(thread) is not str or not thread.strip() or len(thread) > 256:
        raise ValueError("invalid receipt")
    return SOURCE, digest(SOURCE, thread)


def _identity(history, grant, run_id):
    check_id(run_id, "run")
    project, task, correlation = history.keys(grant)
    return (project, task, correlation, scope(grant.session)[1],
            digest(grant.session.project_id, grant.issue_id), digest(run_id))


def bind(history, grant, run_id, thread):
    """Claim a fresh thread before sending the first order. Never backfill."""
    key = receipt_key(thread)
    identity = _identity(history, grant, run_id)
    with history.db as db:
        db.execute("BEGIN IMMEDIATE")
        history.ready(grant)
        for table in ("token_receipts_v1", "telemetry_seen_v1"):
            if exists(db, table) and db.execute(
                    f"SELECT 1 FROM {table} WHERE source=? AND receipt=?", key).fetchone():
                raise PermissionError("used receipt")
        db.execute("""CREATE TABLE IF NOT EXISTS task_usage_v1(
            source TEXT NOT NULL, receipt BLOB NOT NULL,
            project BLOB NOT NULL, task BLOB NOT NULL, correlation BLOB NOT NULL,
            channel BLOB NOT NULL, issue BLOB NOT NULL, run BLOB NOT NULL,
            PRIMARY KEY(source,receipt), UNIQUE(project,task), UNIQUE(project,correlation))""")
        if not db.execute("INSERT OR IGNORE INTO task_usage_v1 VALUES(?,?,?,?,?,?,?,?)",
                          (*key, *identity)).rowcount:
            raise PermissionError("used thread or attempt")


def task_usage(history, grant, run_id):
    """Return private counters for one exact confirmed attempt, or no detail."""
    identity = _identity(history, grant, run_id)
    db = history.db
    if not exists(db, "task_usage_v1") or not exists(db, "token_receipts_v1"):
        return None
    row = db.execute("""SELECT input_count,output_count,cached,writes
        FROM task_usage_v1 JOIN token_receipts_v1 USING(source,receipt,project,channel)
        JOIN markers USING(project,task,correlation)
        WHERE source=? AND project=? AND task=? AND correlation=? AND channel=?
          AND issue=? AND run=? AND phase='confirmed' AND unit='tokens'""",
                     (SOURCE, *identity)).fetchone()
    return dict(zip(FIELDS, row)) if row else None


def _check_binding(history, session, key, grant, run_id):
    db = history.db
    binding = None
    if exists(db, "task_usage_v1"):
        binding = db.execute("""SELECT project,task,correlation,channel,issue,run
            FROM task_usage_v1 WHERE source=? AND receipt=?""", key).fetchone()
    if grant is None and run_id is None and binding is None:
        return  # Legacy unscoped receipt.
    if (grant is None or run_id is None or session != grant.session
            or binding != _identity(history, grant, run_id)):
        raise PermissionError("receipt scope mismatch")
    if not db.execute("""SELECT 1 FROM markers
            WHERE project=? AND task=? AND correlation=? AND phase='confirmed'""",
                      history.keys(grant)).fetchone():
        raise PermissionError("unconfirmed task")


def record(history, session, thread, total, *, grant=None, run_id=None):
    """Call once at completion, never sum intermediate cumulative notifications."""
    key = receipt_key(thread)
    values = counts(total)
    project, channel = scope(session)
    db = history.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        _check_binding(history, session, key, grant, run_id)
        db.execute("""CREATE TABLE IF NOT EXISTS token_receipts_v1(
            source TEXT NOT NULL, receipt BLOB NOT NULL,
            project BLOB NOT NULL, channel BLOB NOT NULL,
            unit TEXT NOT NULL CHECK(unit='tokens'),
            input_count INTEGER, output_count INTEGER, cached INTEGER, writes INTEGER,
            PRIMARY KEY(source,receipt))""")
        db.execute("""CREATE INDEX IF NOT EXISTS token_scope_v1
                      ON token_receipts_v1(project,channel)""")
        if exists(db, "telemetry_seen_v1"):
            seen = db.execute("SELECT signature FROM telemetry_seen_v1 WHERE source=? AND receipt=?",
                              key).fetchone()
            if seen:
                if seen != (fingerprint(project, channel, values),):
                    raise ValueError("conflicting archived receipt")
                return False
        prior = db.execute("""SELECT project,channel,input_count,output_count,cached,writes
            FROM token_receipts_v1 WHERE source=? AND receipt=?""", key).fetchone()
        if prior is not None:
            if prior != (project, channel, *values):
                raise ValueError("conflicting receipt")
            return False
        if grant is not None:
            # Marker keys alone do not identify the issue or session.
            project_id = session.project_id
            if not exists(db, "marker_events_v1") or not db.execute("""
                    SELECT 1 FROM marker_events_v1
                    WHERE project=? AND task=? AND correlation=? AND session=? AND agent=?
                      AND issue=? AND kind='orchestrator' AND detail='acknowledged'""",
                    (*history.keys(grant), digest(project_id, session.session_id),
                     digest(project_id, session.agent_id), digest(project_id, grant.issue_id))).fetchone():
                raise PermissionError("missing scoped acknowledgment")
        db.execute("""CREATE TABLE IF NOT EXISTS token_dates_v1(
            source TEXT NOT NULL, receipt BLOB NOT NULL,
            day TEXT NOT NULL DEFAULT CURRENT_DATE, PRIMARY KEY(source,receipt))""")
        db.execute("INSERT INTO token_dates_v1(source,receipt) VALUES(?,?)", key)
        db.execute("INSERT INTO token_receipts_v1 VALUES(?,?,?,?,'tokens',?,?,?,?)",
                   (*key, project, channel, *values))
        return True


def summary(history, project, session=None):
    """Rebuild from receipts. Python integers avoid overflow across receipts."""
    if history.db.in_transaction:
        return _summary(history, project, session)
    with history.db:
        history.db.execute("BEGIN")
        return _summary(history, project, session)


def _summary(history, project, session):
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
    totals = Totals()
    if exists(history.db, "token_receipts_v1"):
        for row in history.db.execute(sql, params):
            totals.add(row)
    for _, prior in archived(history.db, *params[1:]):
        totals.merge(prior)
    metrics = {}
    for key, known, subtotal in zip(FIELDS, totals.known, totals.sums):
        complete = known > 0 and known == totals.receipts
        metrics[key] = dict(known=known, subtotal=subtotal if known else None,
                            total=subtotal if complete else None,
                            status="complete" if complete else "incomplete" if known else "unavailable")
    return dict(source=SOURCE, unit="tokens", receipts=totals.receipts, metrics=metrics)


if __name__ == "__main__":
    from acc.bridge import DEMO
    if len(sys.argv) != 1:
        sys.exit("No arguments accepted")
    try:
        with journal(readonly=True) as history:
            print(json.dumps(summary(history, DEMO.session.project_id), indent=2))
    except (OSError, ValueError, RuntimeError):
        sys.exit("Usage history unavailable")
