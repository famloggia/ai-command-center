"""Separate rehearsal and owner-confirmed scopes in the private pilot journal."""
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
        _table(db)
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


def _table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS pilot_consent_v1(
        scope BLOB PRIMARY KEY NOT NULL,
        spent INTEGER NOT NULL CHECK(spent IN (0,1)))""")


def live_reason(head):
    if type(head) is not str or not re.fullmatch("[0-9a-f]{40}", head):
        raise PermissionError("invalid pilot revision")
    return ("Autorizza una sola prova reale ACC-047. Aurora poi Beacon, un Developer, "
            "massimo due turni per progetto, solo quota inclusa, nessun acquisto "
            "o nuovo tentativo. Revisione " + head)


def claim_live(history, head, reason):
    """Record the verified decision directly as spent. No reusable pending grant."""
    if type(reason) is not str or reason != live_reason(head):
        raise PermissionError("invalid live scope")
    key = digest(ORIGIN, "ACC-047", "live-v1", head)
    with history.db as db:
        db.execute("BEGIN IMMEDIATE")
        _table(db)
        if db.execute("INSERT OR IGNORE INTO pilot_consent_v1 VALUES(?,1)", (key,)).rowcount != 1:
            raise PermissionError("live decision already spent")
