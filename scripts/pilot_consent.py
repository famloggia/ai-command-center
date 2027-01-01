"""One local rehearsal decision per exact scope. No CLI or live authority."""
import re

from acc.current_session import ORIGIN
from acc.journal import digest, journal
from acc.rollup import exists


def _key(head, decision):
    if type(head) is not str or not re.fullmatch("[0-9a-f]{40}", head):
        raise PermissionError("invalid pilot revision")
    expected = f"rehearse {head} Aurora Beacon one-developer two-turns-each included-only no-retry"
    if type(decision) is not str or decision != expected:
        raise PermissionError("missing scoped decision")
    return digest(ORIGIN, "ACC-047", "rehearsal-v1", decision)


def register(head, decision):
    """Trusted setup only. Tests register synthetic decisions in disposable journals."""
    key = _key(head, decision)
    with journal() as history, history.db as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS pilot_consent_v1(
            scope BLOB PRIMARY KEY NOT NULL,
            spent INTEGER NOT NULL CHECK(spent IN (0,1)))""")
        if db.execute("INSERT OR IGNORE INTO pilot_consent_v1 VALUES(?,0)", (key,)).rowcount != 1:
            raise PermissionError("decision already recorded")


def consume(head, decision):
    """Commit before dispatch. Never create a grant or restore one on failure."""
    key = _key(head, decision)
    with journal() as history, history.db as db:
        db.execute("BEGIN IMMEDIATE")
        if not exists(db, "pilot_consent_v1") or db.execute(
                "UPDATE pilot_consent_v1 SET spent=1 WHERE scope=? AND spent=0",
                (key,)).rowcount != 1:
            raise PermissionError("decision missing or spent")
