"""Private local marker history. Never persist payloads or account metadata."""
import hashlib
import os
import pwd
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path

from acc.current_session import ORIGIN


def digest(*parts):
    return hashlib.sha256("\0".join(parts).encode()).digest()


class Journal:
    def __init__(self, db):
        self.db = db

    def collector(self, grant):
        from acc.collector import Collector
        return Collector(self.db, grant)

    def pending(self, project):
        return self.db.execute(
            "SELECT seq,phase FROM markers WHERE project=? AND phase IN ('dispatching','result')",
            (digest(project),)).fetchone()

    def ready(self, grant):
        if self.pending(grant.session.project_id) or self.db.execute(
                "SELECT 1 FROM markers WHERE project=? AND (task=? OR correlation=?)",
                self.keys(grant)).fetchone():
            raise PermissionError("duplicate or unresolved marker")

    @staticmethod
    def keys(grant):
        project = grant.session.project_id
        return digest(project), digest(project, grant.task_id), digest(project, grant.correlation_id)

    def reserve(self, grant):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.ready(grant)
            self.db.execute("INSERT INTO markers(project,task,correlation,phase) "
                            "VALUES(?,?,?,'dispatching')", self.keys(grant))

    def advance(self, grant, phase):
        previous = {"result": "dispatching", "confirmed": "result"}[phase]
        with self.db:
            changed = self.db.execute(
                "UPDATE markers SET phase=? WHERE project=? AND task=? AND correlation=? AND phase=?",
                (phase, *self.keys(grant), previous))
            if changed.rowcount != 1:
                raise PermissionError("unexpected marker state")

    def retire(self, project, seq, phase):
        with self.db:
            changed = self.db.execute(
                "UPDATE markers SET phase='retired' WHERE project=? AND seq=? AND phase=? "
                "AND phase IN ('dispatching','result')", (digest(project), seq, phase))
            if changed.rowcount != 1:
                raise PermissionError("stale review")


@contextmanager
def journal(home=None, *, readonly=False):
    if home is None:
        home = Path(pwd.getpwuid(os.geteuid()).pw_dir)
    directory = home / (".ai-command-center-history-" + digest(ORIGIN).hex())
    new = False
    if not readonly:
        try:
            directory.mkdir(mode=0o700)
            new = True
        except FileExistsError:
            pass
    info = directory.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o700):
        raise PermissionError("private directory required")
    path = directory / "markers.sqlite"
    if new:
        path.touch(mode=0o600, exist_ok=False)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o600):
        raise PermissionError("private file required")
    try:
        mode = "ro" if readonly else "rw"
        with closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=3)) as db:
            if readonly:
                db.execute("PRAGMA query_only=ON")
                if db.execute("PRAGMA user_version").fetchone() != (1,):
                    raise ValueError("invalid marker history")
                yield Journal(db)
                return
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA fullfsync=ON")
            if new:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("""CREATE TABLE markers(
                        seq INTEGER PRIMARY KEY, project BLOB NOT NULL, task BLOB NOT NULL,
                        correlation BLOB NOT NULL, phase TEXT NOT NULL CHECK(
                        phase IN ('dispatching','result','confirmed','retired')),
                        UNIQUE(project,task), UNIQUE(project,correlation))""")
                    db.execute("PRAGMA user_version=1")
            if (db.execute("PRAGMA user_version").fetchone() != (1,) or
                    db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]):
                raise ValueError("invalid marker history")
            yield Journal(db)
    except sqlite3.Error:
        raise RuntimeError("marker history unavailable") from None
