"""One trusted local marker route per synthetic project, under the developer lock."""
import secrets

from acc.collector import Collector
from acc.journal import Journal, digest
from acc.permissions import MarkerPermissions
from acc.relay import exchange


class _RouteCollector(Collector):
    def __init__(self, route, grant):
        super().__init__(route.db, grant)
        self.route = route

    def _check(self):
        # Runs inside the append transaction, including error paths.
        self.route.current()
        return super()._check()


class _RouteHistory(Journal):
    """Journal.reserve calls ready again inside its immediate transaction."""

    def __init__(self, history, grant):
        super().__init__(history.db)
        self.grant = grant
        self.project = digest(grant.session.project_id)
        self.generation = secrets.token_bytes(32)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            super().ready(grant)
            if super().collector(grant).after():
                raise PermissionError("use a fresh correlation after partial delivery")
            self.db.execute("""CREATE TABLE IF NOT EXISTS marker_routes_v1(
                project BLOB PRIMARY KEY, generation BLOB NOT NULL)""")
            self.db.execute("INSERT OR REPLACE INTO marker_routes_v1 VALUES(?,?)",
                            (self.project, self.generation))

    def collector(self, grant):
        return _RouteCollector(self, grant)

    def current(self):
        if not self.db.execute(
                "SELECT 1 FROM marker_routes_v1 WHERE project=? AND generation=?",
                (self.project, self.generation)).fetchone():
            raise PermissionError("stale route")

    def ready(self, grant):
        if grant != self.grant:
            raise PermissionError("foreign grant")
        self.current()
        super().ready(grant)


def connect(history, grant, recheck):
    """Only trusted setup may replace a route. Incoming frames never select a grant."""
    permissions = MarkerPermissions([(grant, recheck)])
    recheck()
    route = _RouteHistory(history, grant)

    def deliver(read, emit):
        exchange(grant, recheck, permissions, route, read, emit)

    return deliver
