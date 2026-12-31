"""Local marker event stream. No arbitrary provider text crosses the SQL boundary."""
from datetime import datetime, timezone

from acc.adapter import Attempt
from acc.journal import digest
from acc.rollup import exists

SAFE = {
    "orchestrator": ("run_marker", "acknowledged"),
    "developer": ("marker_finished",),
    "start": ("marker",),
    "stdout": ("acc-ready",),
    "stderr": (),
    "error": ("timeout", "disconnected", "denied", "invalid", "incomplete"),
}


def minimize(kind, value):
    if type(kind) is not str:
        raise ValueError("invalid event kind")
    if kind == "end":
        if type(value) is not int or not -(2**31) <= value < 2**31:
            raise ValueError("invalid exit code")
        return str(value)
    if kind not in SAFE:
        raise ValueError("unknown event")
    return value if type(value) is str and value in SAFE[kind] else "[redacted]"


class Collector:
    """One trusted attempt. Source positions restart at one for full replay."""

    def __init__(self, db, grant):
        if not isinstance(grant, Attempt):
            raise ValueError("attempt required")
        self.db = db
        session = grant.session
        project = session.project_id
        self.key = (digest(project), digest(project, grant.correlation_id))
        self.binding = (digest(project, session.session_id), digest(project, session.agent_id),
                        digest(project, grant.issue_id), digest(project, grant.task_id))
        self.position = 0
        db.execute("""CREATE TABLE IF NOT EXISTS marker_events_v1(
            id INTEGER PRIMARY KEY, project BLOB NOT NULL, correlation BLOB NOT NULL, session BLOB NOT NULL,
            agent BLOB NOT NULL, issue BLOB NOT NULL, task BLOB NOT NULL,
            position INTEGER NOT NULL, observed TEXT NOT NULL, kind TEXT NOT NULL,
            detail TEXT NOT NULL, UNIQUE(project,correlation,position))""")

    def _check(self):
        if exists(self.db, "telemetry_streams_v1") and self.db.execute(
                "SELECT 1 FROM telemetry_streams_v1 WHERE project=? AND correlation=?", self.key).fetchone():
            raise PermissionError("archived stream")
        row = self.db.execute("""SELECT session,agent,issue,task,position FROM marker_events_v1
            WHERE project=? AND correlation=? ORDER BY position DESC LIMIT 1""", self.key).fetchone()
        if row and row[:4] != self.binding:
            raise PermissionError("stream scope mismatch")
        return row[4] if row else 0

    def append(self, position, kind, value):
        if type(position) is not int or not 1 <= position < 2**63:
            raise ValueError("invalid event position")
        detail = minimize(kind, value)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            last = self._check()
            if position <= last:
                prior = self.db.execute("""SELECT kind,detail FROM marker_events_v1
                    WHERE project=? AND correlation=? AND position=?""",
                                        (*self.key, position)).fetchone()
                if prior != (kind, detail):
                    raise ValueError("conflicting replay")
                return False
            if position != last + 1:
                raise ValueError("event gap")
            stamp = datetime.now(timezone.utc).isoformat(timespec="microseconds")
            cursor = None
            if exists(self.db, "telemetry_streams_v1"):
                # Never reuse a cursor from a removed event.
                cursor = self.db.execute("""SELECT 1 + max(
                    coalesce((SELECT max(id) FROM marker_events_v1),0),
                    coalesce((SELECT max(last_id) FROM telemetry_streams_v1),0))""").fetchone()[0]
            self.db.execute("INSERT INTO marker_events_v1 VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                            (cursor, *self.key, *self.binding, position, stamp, kind, detail))
        return True

    def emit(self, kind, value):
        self.append(self.position + 1, kind, value)
        self.position += 1

    def after(self, cursor=0):
        """Resume from a committed position. No command is executed on read."""
        if type(cursor) is not int or not 0 <= cursor <= self._check():
            raise ValueError("invalid cursor")
        return self.db.execute("""SELECT position,observed,kind,detail FROM marker_events_v1
            WHERE project=? AND correlation=? AND session=? AND agent=? AND issue=? AND task=?
            AND position>? ORDER BY position""", (*self.key, *self.binding, cursor)).fetchall()


def resume(history, session, cursor=0, limit=100):
    """Page across attempts using a durable local cursor, without raw task IDs."""
    if (type(cursor) is not int or not 0 <= cursor < 2**63 or
            type(limit) is not int or not 1 <= limit <= 500):
        raise ValueError("invalid event page")
    if not history.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                              "AND name='marker_events_v1'").fetchone():
        if cursor:
            raise ValueError("missing event stream")
        return []
    project = session.project_id
    scope = (digest(project), digest(project, session.session_id), digest(project, session.agent_id))
    if cursor and not history.db.execute("""SELECT 1 FROM marker_events_v1
            WHERE project=? AND session=? AND agent=? AND id=?""", (*scope, cursor)).fetchone():
        raise ValueError("cursor outside session")
    rows = history.db.execute("""SELECT id,observed,task,correlation,position,kind,detail
        FROM marker_events_v1 WHERE project=? AND session=? AND agent=? AND id>?
        ORDER BY id LIMIT ?""", (*scope, cursor, limit))
    return [dict(cursor=index, timestamp=stamp, task_id="task_" + task.hex()[:40],
                 correlation_id="corr_" + corr.hex()[:40], position=position,
                 kind=kind, detail=detail)
            for index, stamp, task, corr, position, kind, detail in rows]
