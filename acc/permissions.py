"""Local, single-use marker permissions for one trusted relay run."""
from threading import Lock

from acc.adapter import Attempt


class MarkerPermissions:
    """One exact ticket and trusted binding callback per synthetic project."""

    def __init__(self, entries):
        self._entries = {}
        self._claimed = set()
        self._lock = Lock()
        for grant, binding in entries:
            if not isinstance(grant, Attempt) or not callable(binding):
                raise ValueError("invalid marker permission")
            project = grant.session.project_id
            if project in self._entries:
                raise ValueError("ambiguous project permission")
            self._entries[project] = (grant, binding)

    def revoke(self, project):
        with self._lock:
            self._entries.pop(project, None)

    def _require(self, grant, binding):
        project = grant.session.project_id
        entry = self._entries.get(project)
        if entry is None or entry[0] != grant or entry[1] is not binding:
            raise PermissionError("marker permission denied")
        return project

    def claim(self, grant, binding):
        # Consume before any I/O. Failed attempts never restore a permission.
        with self._lock:
            project = self._require(grant, binding)
            if project in self._claimed:
                raise PermissionError("marker permission consumed")
            self._claimed.add(project)

    def verify(self, grant, binding):
        with self._lock:
            if self._require(grant, binding) not in self._claimed:
                raise PermissionError("unclaimed marker permission")
        binding()
        # A revocation can occur during the provider check.
        with self._lock:
            self._require(grant, binding)
