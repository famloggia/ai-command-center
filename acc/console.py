"""Bounded read-only view over the one authorized local marker channel."""
from datetime import datetime, timedelta, timezone

from acc.bridge import DEMO

from acc.collector import minimize
from acc.journal import digest, journal

DEMO_START = datetime.now(timezone.utc).replace(microsecond=0)
LIMIT = 240
LOCAL = ("AI Command Center", "Relay locale")
CHANNELS = (("Aurora", "Sviluppo"), ("Aurora", "Verifica"), ("Beacon", "Integrazione"))


def local_rows(home=None):
    session = DEMO.session
    project = session.project_id
    scope = digest(project), digest(project, session.session_id), digest(project, session.agent_id)
    with journal(home, readonly=True) as history:
        db = history.db
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                          "AND name='marker_events_v1'").fetchone():
            return []
        rows = db.execute("""SELECT id,observed,task,correlation,position,kind,detail
            FROM marker_events_v1 WHERE project=? AND session=? AND agent=?
            ORDER BY id DESC LIMIT ?""", (*scope, LIMIT + 1)).fetchall()
    result = []
    for key, stamp, task, corr, position, kind, value in reversed(rows):
        if (type(key) is not int or type(position) is not int or position < 1
                or type(task) is not bytes or type(corr) is not bytes or len(task) != 32 or len(corr) != 32):
            raise ValueError("invalid event")
        when = datetime.fromisoformat(stamp)
        if when.tzinfo != timezone.utc:
            raise ValueError("UTC required")
        detail = minimize(kind, int(value) if kind == "end" else value)
        result.append((key, when, task.hex()[:16], corr.hex()[:16], position, kind, detail, *LOCAL))
    return result


def examples(now):
    cycle = (("orchestrator", "run_marker"), ("start", "marker"), ("stdout", "acc-ready"),
             ("end", "0"), ("developer", "marker_finished"), ("orchestrator", "acknowledged"))
    anchor = int(now.timestamp()) // 2
    rows = []
    for i in range(anchor - anchor % 6 - 18, anchor + 1):
        block, step = divmod(i, 6)
        project, session = CHANNELS[block % 2]
        stamp = datetime.fromtimestamp(i * 2, timezone.utc)
        rows.append((i, stamp, f"{block:08x}", str(block), step + 1, *cycle[step], project, session))
    for pos, kind, text in [(1, "start", "marker"), (3, "stderr", "[redacted]"),
                            (4, "error", "disconnected")]:
        rows.append((pos, DEMO_START - timedelta(seconds=190-pos),
                     "b1700e11", "b", pos, kind, text, *CHANNELS[2]))
    return sorted(rows, key=lambda row: row[0])


def snapshot(demo, home=None, now=None):
    now = now or datetime.now(timezone.utc)
    rows = examples(now) if demo else local_rows(home)
    last = {}
    events = []
    for index, (key, stamp, task, corr, pos, kind, detail, project, session) in enumerate(rows):
        stream = (project, session, corr)
        # A clipped window may start halfway through a command.
        previous = last.get(stream, pos - 1 if len(rows) > LIMIT and index == 0 else 0)
        if pos <= previous:
            raise ValueError("invalid sequence")
        last[stream] = pos
        events.append(dict(id=key, time=stamp.isoformat(timespec="milliseconds"), task=task, kind=kind, detail=detail,
                           project=project, session=session, gap=pos-previous-1))
    return dict(demo=demo, channels=CHANNELS if demo else [LOCAL], now=now.isoformat(),
                truncated=len(events) > LIMIT, events=events[-LIMIT:])
