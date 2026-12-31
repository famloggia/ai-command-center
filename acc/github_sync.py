"""Read-only, bounded synchronization for one verified GitHub mapping."""
import re
import time
from copy import deepcopy
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlencode, urlsplit

from acc.github import Mapping, check, positive, request, verify


def rows(path, params, credential, repository_id=None):
    """Only take the continuation value from GitHub. Rebuild the entire URL."""
    allowed = {path}
    if repository_id:
        allowed.add(f"/repositories/{repository_id}/" + path.split("/")[-1])
    query = dict(params, per_page=20)
    seen = set()
    for _ in range(100):
        url = path + "?" + urlencode(query)
        batch, link = request(url, credential, 4 * 1024 * 1024)
        check(type(batch) is list and len(batch) <= 20)
        for row in batch:
            check(type(row) is dict and positive(row["id"]))
            yield row
        links = re.findall(r'<([^>]+)>;\s*rel="next"', link)
        if not links:
            check(not re.search(r'rel\s*=\s*"?next\b', link, re.I))
            return
        check(len(links) == 1)
        url = urlsplit(links[0])
        check(url.scheme == "https" and url.netloc == "api.github.com" and url.path in allowed)
        continuation = parse_qs(url.query)
        key = "after" if "after" in continuation or not repository_id else "page"
        values = continuation.get(key, [])
        check(len(values) == 1 and 0 < len(values[0]) <= 512)
        value = values[0]
        check(value not in seen and (key == "after" or value == str(int(query.get(key, 1)) + 1)))
        seen.add(value)
        if key == "after" and "page" in continuation:
            expected = str(int(query.get("page", 1)) + 1)
            check(continuation["page"] == [expected])
            query["page"] = expected
        query[key] = value
    raise ValueError("pagination limit")


def insert(records, key, value):
    check(key not in records or records[key] == value)
    records[key] = value


@dataclass
class Snapshot:
    issues: dict
    milestones: dict
    fields: dict
    project_requested: bool
    revisions: dict = field(default_factory=dict)

    def summary(self):
        return dict(issues=len(self.issues), milestones=len(self.milestones),
                    closed=sum(i["state"] == "closed" for i in self.issues.values()),
                    labeled=sum(bool(i["labels"]) for i in self.issues.values()),
                    project_items=len(self.fields) if self.project_requested else None)


class Sync:
    def __init__(self, mapping, project=None, fields=()):
        check(isinstance(mapping, Mapping))
        if project is not None:
            check(mapping.account and positive(project) and 0 < len(fields) <= 50
                  and all(map(positive, fields)) and len(set(fields)) == len(fields))
        else:
            check(not fields)
        self._scope = mapping, project, tuple(fields)
        self._last = None
        self._expires = 0

    def read(self, credential=None, *, refresh=False):
        mapping, project, fields = self._scope
        verify(mapping, credential)
        # Revalidate issue and Project permissions on every authenticated read.
        if self._last is not None and not mapping.account and not refresh and time.monotonic() < self._expires:
            return deepcopy(self._last)
        root = "/repos/" + mapping.repository
        milestones, issues, board, revisions = {}, {}, {}, {}
        for m in rows(root + "/milestones", {"state": "all"}, credential, mapping.repository_id):
            check(type(m["title"]) is str and positive(m["number"]) and m["state"] in ("open", "closed"))
            insert(milestones, m["id"], dict(number=m["number"], title=m["title"], state=m["state"]))
        order = {"state": "all", "sort": "created", "direction": "asc"}
        for i in rows(root + "/issues", order, credential, mapping.repository_id):
            if "pull_request" in i:
                continue
            check(type(i["title"]) is str and positive(i["number"]) and i["state"] in ("open", "closed"))
            check(i["url"] == "https://api.github.com" + root + "/issues/" + str(i["number"]))
            mid = i["milestone"]["id"] if i["milestone"] is not None else None
            check(mid is None or (positive(mid) and mid in milestones))
            check(type(i["labels"]) is list and all(type(label["name"]) is str for label in i["labels"]))
            labels = sorted({label["name"] for label in i["labels"]})
            insert(revisions, ("issue", i["id"]), i.get("updated_at"))
            insert(issues, i["id"], dict(number=i["number"], title=i["title"], state=i["state"],
                                         milestone=mid, labels=labels))
        for records in (issues, milestones):
            check(len({r["number"] for r in records.values()}) == len(records))
        if project:
            owner = mapping.repository.split("/")[0]
            path = "/".join(("", "users", owner, "projectsV2", str(project), "items"))
            params = {"q": "repo:" + mapping.repository, "fields": ",".join(map(str, fields))}
            for item in rows(path, params, credential):
                if item["content_type"] != "Issue" or item.get("archived_at"):
                    continue
                content = item["content"]
                if content is None:
                    continue
                check(type(content) is dict and positive(content["id"]))
                if content["id"] not in issues:
                    continue
                key = content["id"]
                check(positive(content["number"]) and content["number"] == issues[key]["number"])
                check(type(item["fields"]) is list)
                values = {}
                for field in item["fields"]:
                    if field["id"] in fields:
                        check(positive(field["id"]))
                        insert(values, field["id"], (field["name"], field["value"]))
                insert(revisions, ("item", key), (item["id"], item.get("updated_at")))
                insert(board, key, values)
        snapshot = Snapshot(issues, milestones, board, bool(project), revisions)
        if not mapping.account:
            self._last = snapshot
        self._expires = time.monotonic() + 60
        return deepcopy(snapshot)
