"""One private offline orchestration history. No action or approval is executed."""
import argparse
import json
import os
import sqlite3
import stat
import sys
from collections import Counter
from contextlib import closing
from datetime import datetime
from html import escape
from pathlib import Path

from acc.adapter import check_id
from acc.dispatch import fields, parse
from acc.evidence import revision
from contracts.v1 import require

DETAILS = {
    "dispatch": ("assigned",),
    "recommendation": ("retry", "pause", "review", "reduce_team"),
    "decision": ("retry", "pause", "resume", "stop", "defer"),
    "approval": ("pending", "approved", "denied", "expired"),
    "blocked": ("dependencies", "capacity", "permission", "approval"),
    "failed": ("timeout", "check", "interrupted"),
    "evidence": ("passed", "failed", "reviewed"),
}
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def validate(event):
    fields(event, "seq utc issue slot kind detail revision")
    for key in ("seq", "issue", "slot"):
        require(type(event[key]) is int and 0 < event[key] < 2**53, "invalid number")
    utc = event["utc"]
    require(type(utc) is str and datetime.strptime(utc, STAMP).strftime(STAMP) == utc, "invalid UTC")
    kind = event["kind"]
    require(type(kind) is str and event["detail"] in DETAILS.get(kind, ()), "unknown event")
    ref = event["revision"]
    require(revision(ref) or (kind != "evidence" and ref is None), "invalid reference")


def assignment(receipt, seq, utc):
    """Project a successful ACC-038 result without copying correlation or attempt."""
    require(type(receipt) is dict and receipt.get("result") == "assigned", "assignment required")
    event = dict(seq=seq, utc=utc, issue=receipt.get("issue"), slot=receipt.get("slot"),
                 kind="dispatch", detail="assigned", revision=None)
    validate(event)
    return event


def history(db, project, batch, *, create=False):
    """Check stored events and compare retries under the same writer lock."""
    check_id(project, "project")
    fields(batch, "project_id events")
    require(batch["project_id"] == project and type(batch["events"]) is list, "wrong stream")
    with db:
        db.execute("BEGIN IMMEDIATE")
        if create:
            db.execute("CREATE TABLE stream (project TEXT NOT NULL, last_seq INTEGER NOT NULL)")
            db.execute("INSERT INTO stream VALUES (?,0)", (project,))
            db.execute("CREATE TABLE timeline (seq INTEGER PRIMARY KEY, body TEXT NOT NULL)")
        (owner, last_seq), = db.execute("SELECT project, last_seq FROM stream")
        require(owner == project, "wrong project")
        rows = []
        for seq, body in db.execute("SELECT seq, body FROM timeline ORDER BY seq"):
            event = parse(body)
            validate(event)
            require(event["seq"] == seq == len(rows) + 1, "broken sequence")
            rows.append(event)
        require(last_seq == len(rows), "incomplete stream")
        for event in batch["events"]:
            validate(event)
            seq = event["seq"]
            if seq <= len(rows):
                require(rows[seq-1] == event, "conflicting replay")
                continue
            require(seq == len(rows) + 1, "sequence gap")
            db.execute("INSERT INTO timeline VALUES (?,?)", (seq, json.dumps(event)))
            rows.append(event)
        if len(rows) != last_seq:
            db.execute("UPDATE stream SET last_seq=?", (len(rows),))
    return sorted(rows, key=lambda e: (e["utc"], e["seq"]))


def public(rows):
    counts = Counter(e["kind"] for e in rows)
    return {key: counts[key] for key in DETAILS}


def page(rows):
    options = "".join(f"<option>{kind}</option>" for kind in DETAILS)
    lines = []
    for event in rows:
        validate(event)
        cells = (event["utc"], event["seq"], "#" + str(event["issue"]), event["slot"],
                 event["kind"], event["detail"], event["revision"] or "—")
        lines.append('<tr data-kind="{}">'.format(event["kind"]) +
                     "".join(f"<td>{escape(str(value))}</td>" for value in cells) + "</tr>")
    return """<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Cronologia locale · ACC</title>
<style>
body{font:16px system-ui;color:#17283f;background:#f2f6fa;margin:5vw auto;width:min(94%,1120px)}
b,output{color:#076356;font-weight:650}h1{margin:.25em 0}
section{display:flex;flex-wrap:wrap;align-items:center;gap:1em;margin:2em 0 1em}
input,select{font:inherit;padding:.6em;border:1px solid #718095;border-radius:.4em}
div{overflow:auto;border-radius:.6em}table{width:100%;border-collapse:collapse;background:white}
td,th{padding:.9em .7em;text-align:left;border-bottom:1px solid #dde5ec;white-space:nowrap}
th{background:#19354d;color:white}td:last-child{white-space:normal;overflow-wrap:anywhere;font:14px monospace}
tr[data-kind=failed],tr[data-kind=blocked]{color:#923719;background:#fff5ee}
</style><body><b>AI COMMAND CENTER · PRIVATO</b><h1>Cronologia locale</h1>
<p>Eventi importati in ordine di tempo. Le approvazioni registrate non autorizzano azioni.</p>
<section><label>Cerca <input type="search" placeholder="Attività, esito, revisione"></label>
<label>Categoria <select><option value="">Tutte</option>""" + options + """</select></label>
<output aria-live="polite"></output></section>
<div><table><thead><tr><th>Ora UTC</th><th>Seq.</th><th>Attività</th><th>Slot</th>
<th>Categoria</th><th>Dettaglio</th><th>Revisione</th></tr></thead><tbody>""" + "".join(lines) + """
</tbody></table></div><script>
const search = document.querySelector('input'), category = document.querySelector('select');
const rows = document.querySelectorAll('tbody tr');
function update() {
  let matches = 0;
  const query = search.value.trim().toLowerCase();
  for (const row of rows) {
    row.hidden = (category.value && category.value !== row.dataset.kind) ||
      !Array.from(row.cells).some(cell => cell.textContent.toLowerCase().includes(query));
    if (!row.hidden) matches++;
  }
  document.querySelector('output').textContent = matches + ' di ' + rows.length + ' eventi';
}
search.oninput = category.onchange = update;
update();
</script></body></html>
"""


def run(root, project, action, batch=None):
    check_id(project, "project")
    require(root.resolve() == root.absolute(), "unsafe directory")
    folder = root / project
    path = folder / "timeline.sqlite"
    if action == "new":
        folder.mkdir(mode=0o700)
        path.touch(mode=0o600, exist_ok=False)
    for item, mode in ((folder, stat.S_IFDIR | 0o700), (path, stat.S_IFREG | 0o600)):
        info = item.lstat()
        require(info.st_uid == os.getuid() and info.st_mode == mode, "unsafe permissions")
    require(info.st_nlink == 1, "shared journal")
    if batch is None:
        batch = dict(project_id=project, events=[])
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        rows = history(db, project, batch, create=action == "new")
    if action == "view":
        with os.fdopen(os.open(folder / f"view-{len(rows)}.html",
                               os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf8") as output:
            output.write(page(rows))
    return public(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("project")
    parser.add_argument("action", choices=["new", "append", "view", "summary"])
    args = parser.parse_args()
    batch = parse(sys.stdin.buffer.read()) if args.action == "append" else None
    print(json.dumps(run(args.root, args.project, args.action, batch)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, RecursionError, OverflowError, OSError, sqlite3.Error):
        sys.exit("STOP check private history, permissions, sequence and output name.")
