"""Pure progress calculations for a single project's complete scope snapshot."""
import re

STATES = {"TODO", "DOING", "VERIFY", "DEPLOYED", "DONE", "BLOCKED", "DECISION"}


class InvalidRelease(ValueError):
    """The snapshot or filter cannot identify an unambiguous release."""


def validate_release(value):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise InvalidRelease("expected a release without surrounding whitespace")


def scope(items, release):
    if release is not None:
        validate_release(release)
    if items is None:
        return None
    if not isinstance(items, list):
        raise ValueError("expected list")
    by_id, parents = {}, set()
    for item in items:
        if not isinstance(item, dict) or set(item) - {
            "id", "release", "state", "eligible", "parent", "verified", "revision"
        }:
            raise ValueError("unknown fields")
        key = item.get("id")
        if type(key) is not int or key < 1 or key in by_id:
            raise ValueError("invalid or duplicate issue")
        if type(item.get("eligible")) is not bool:
            raise ValueError("explicit eligibility required")
        validate_release(item.get("release"))
        state = item.get("state")
        if state is not None and (not isinstance(state, str) or state not in STATES):
            raise ValueError("invalid status")
        if type(item.get("verified", False)) is not bool:
            raise ValueError("invalid verification")
        revision = item.get("revision")
        if revision is not None and (not isinstance(revision, str)
                                     or not re.fullmatch("[a-f0-9]{40}", revision)):
            raise ValueError("invalid revision")
        parent = item.get("parent")
        if parent is not None:
            if type(parent) is not int or parent <= 0:
                raise ValueError("invalid parent")
            parents.add(parent)
        by_id[key] = item
    for key in parents:
        path = set()
        while key is not None:
            if key in path or key not in by_id:
                raise ValueError("cyclic or incomplete hierarchy")
            path.add(key)
            key = by_id[key].get("parent")
    return {k: row for k, row in by_id.items()
            if k not in parents and row["eligible"]
            and (release is None or row["release"] == release)}


def progress(items, release=None, previous=None):
    """Report leaf counts and scope changes without imputing missing data."""
    now = scope(items, release)
    before = scope(previous, release)
    result = dict(done=None, total=None, percent=None, unknown=None, unverified=None,
                  previous_total=None if before is None else len(before),
                  delta=None, added=None, removed=None)
    if now is None:
        return result
    completed = [i for i in now.values() if i.get("state") == "DONE"]
    done = sum(1 for i in completed if i.get("verified") and i.get("revision"))
    result.update(done=done, total=len(now), unknown=sum(i.get("state") is None
                                                       for i in now.values()),
                  unverified=len(completed) - done,
                  percent=((1000 * done) // len(now)) / 10 if now else None)
    if before is not None:
        result.update(delta=len(now) - len(before), added=len(now.keys() - before.keys()),
                      removed=len(before.keys() - now.keys()))
    return result
