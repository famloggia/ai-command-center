"""Preview a board transition. Optionally append one approved issue comment."""
import getpass
import http.client
import json
import sqlite3
import sys
import warnings
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from acc.github import LIMIT, Parser, RateLimit, check, get, positive, registered
from acc.github_sync import Sync, emit
from acc.progress import STATES
from contracts.v1 import unique_fields


@dataclass(frozen=True)
class Observation:
    issue_id: int
    number: int
    item_id: int
    issue_revision: str
    item_revision: str
    state: str
    closed: bool


def observe(snapshot, number, field):
    """Use the exact Status field. Closure alone never proves DONE."""
    check(positive(number) and positive(field) and snapshot.project_requested)
    key, = [k for k, row in snapshot.issues.items() if row["number"] == number]
    name, option = snapshot.fields[key][field]
    check(name == "Status" and type(option) is dict and option["name"] in STATES)
    item, updated = snapshot.revisions["item", key]
    revision = snapshot.revisions["issue", key]
    check(positive(key) and positive(item) and all(type(v) is str and v for v in (revision, updated)))
    state = snapshot.issues[key]["state"]
    check(state in ("open", "closed"))
    return Observation(key, number, item, revision, updated, option["name"], state == "closed")


def reconcile(before, current, target):
    check(target in STATES)
    if (before.issue_id, before.number, before.item_id) != (current.issue_id, current.number, current.item_id):
        return "conflict"
    if current.closed != (current.state == "DONE"):
        return "conflict"
    if current.state == target:
        return "aligned"
    if current != before or current.closed:
        return "conflict"
    return "pending"


def _append(mapping, credential, number, body):
    """One POST to a fixed endpoint. Never retry a potentially accepted write."""
    path = f"/repos/{mapping.repository}/issues/{number}"
    headers = {"User-Agent": "AI-Command-Center", "Content-Type": "application/json",
               "Authorization": "Bearer " + credential}
    with closing(http.client.HTTPSConnection("api.github.com", timeout=10)) as client:
        client.set_debuglevel(0)
        client.request("POST", path + "/comments", body=json.dumps({"body": body}), headers=headers)
        with client.getresponse() as response:
            if response.status == 429 or (response.status == 403 and (
                    response.headers.get("X-RateLimit-Remaining") == "0" or response.headers.get("Retry-After"))):
                raise RateLimit()
            check(response.status == 201 and response.headers.get_content_type() == "application/json")
            raw = response.read(LIMIT + 1)
            check(len(raw) <= LIMIT)
            receipt = json.loads(raw, object_pairs_hook=unique_fields)
    check(positive(receipt["id"]) and receipt["issue_url"] == "https://api.github.com" + path)
    saved = get(f"/repos/{mapping.repository}/issues/comments/{receipt['id']}", credential)
    check(positive(saved["id"]) and saved["id"] == receipt["id"] and saved["issue_url"] == receipt["issue_url"]
          and saved["body"] == body and saved["user"]["id"] == mapping.account_id)


def propose(mapping, project, field, number, target, credential, *, confirm=None, recheck=None):
    """Trusted local caller supplies approval and catalog callbacks only in write mode."""
    check(mapping.account and target in STATES and positive(number) and positive(project) and positive(field))
    sync = Sync(mapping, project, (field,), audit=emit, actor="workflow")

    def read():
        return observe(sync.read(credential, refresh=True), number, field)

    before = read()
    outcome = reconcile(before, before, target)
    if outcome != "pending":
        return outcome
    body = f"Workflow proposal only · {before.state} → {target}. Requires review. No status change or acceptance."
    if confirm is None:
        return "preview " + body
    check(callable(recheck) and callable(confirm))
    if confirm(mapping, project, field, number, body) is not True:
        return "declined"
    check(recheck() == mapping)
    result = reconcile(before, read(), target)
    if result != "pending":
        return result
    remote = get(f"/repos/{mapping.repository}/issues/{number}", credential)
    if ("pull_request" in remote or remote["id"] != before.issue_id or remote["state"] != "open"
            or remote["updated_at"] != before.issue_revision or remote["number"] != number):
        return "conflict"
    check(recheck() == mapping)
    _append(mapping, credential, number, body)
    after = read()
    # Our own comment may change the issue timestamp, never the board item.
    if (after.issue_id, after.number, after.item_id, after.item_revision, after.state, after.closed) != (
            before.issue_id, number, before.item_id, before.item_revision, before.state, False):
        return "comment verified, board changed, review required"
    return "comment verified, transition pending"


def approve(mapping, project, field, number, body):
    check(sys.stdin.isatty() and sys.stdout.isatty())
    print(f"{mapping.account} on {mapping.visibility} repository {mapping.repository} issue #{number}")
    print(f"Project {project}, field {field}. Append this visible comment once?")
    print(body)
    return input("Type APPEND to confirm: ") == "APPEND"


def main():
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--store", type=Path, default=Path.home() / ".ai-command-center")
    parser.add_argument("--approval", type=Path, required=True)
    for name in ("project", "field", "issue"):
        parser.add_argument("--" + name, type=int, required=True)
    parser.add_argument("--target", choices=sorted(STATES), required=True)
    parser.add_argument("--append-proposal", action="store_true")
    args = parser.parse_args()

    def load():
        return registered(args.store, args.approval)

    mapping = load()
    check(mapping.account and sys.stdin.isatty() and sys.stdout.isatty())
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        credential = getpass.getpass("Existing authorized GitHub credential (hidden): ")
    result = propose(mapping, args.project, args.field, args.issue, args.target, credential,
                     confirm=approve if args.append_proposal else None, recheck=load)
    print(result)
    if result == "conflict" or "review required" in result:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except RateLimit:
        sys.exit("STOP GitHub rate limit. Check the issue before any retry.")
    except (OSError, RuntimeError, TypeError, ValueError, KeyError, EOFError, KeyboardInterrupt,
            http.client.HTTPException, sqlite3.Error, getpass.GetPassWarning):
        sys.exit("STOP workflow unverified. Inspect the issue before any retry.")
