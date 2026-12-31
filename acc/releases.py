"""Generate a read-only local dashboard for one reviewed Command Center snapshot."""
import argparse
import json
import sys
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

from acc.evidence import review
from acc.github import CURRENT, positive
from acc.progress import progress, scope
from contracts.v1 import unique_fields

BASE = "https://github.com/" + CURRENT.repository
ORDER = ("TODO", "DOING", "VERIFY", "DEPLOYED", "DONE", "BLOCKED", "DECISION")


def require(ok):
    if not ok:
        raise ValueError("invalid delivery snapshot")


def summarize(data):
    require(type(data) is dict and set(data) == {"iteration", "date", "focus", "items"})
    require(positive(data["iteration"]) and date.fromisoformat(data["date"]).isoformat() == data["date"])
    require(type(data["items"]) is list and type(data["focus"]) is list)
    items, extra = [], {}
    for raw in data["items"]:
        require(type(raw) is dict)
        item = raw.copy()
        title = item.pop("title")
        deps = item.pop("depends", None)
        require(type(title) is str and title.strip() and len(title) <= 180)
        require(deps is None or (type(deps) is list and all(map(positive, deps))
                                 and len(set(deps)) == len(deps) and item["id"] not in deps))
        delivery = None
        if "delivery" in item:
            delivery = review(item["id"], item.pop("delivery"), item.get("revision"))
            if not delivery.supports_acceptance:
                require(type(item.get("verified", False)) is bool)
                item["verified"] = False
        items.append(item)
        extra[item["id"]] = title, deps, delivery

    leaves = scope(items, None)
    focus = data["focus"]
    require(all(map(positive, focus)) and len(set(focus)) == len(focus) and set(focus) <= leaves.keys())

    def accepted(key):
        row = leaves.get(key, {})
        return bool(row.get("state") == "DONE" and row.get("verified") and row.get("revision"))

    def group(keys):
        rows = [leaves[k] for k in keys]
        scores = progress([{k: v for k, v in row.items() if k != "parent"} for row in rows])
        counts = Counter(row.get("state") for row in rows)
        waiting = {}
        for k in keys:
            deps = extra[k][1]
            if not accepted(k):
                waiting[k] = None if deps is None else [d for d in deps if not accepted(d)]
        return dict(**scores, counts={s: counts[s] for s in ORDER}, active=counts["DOING"],
                    remaining=len(rows) - scores["done"], waiting=waiting, keys=list(keys))

    releases = sorted({row["release"] for row in items})
    groups = [("Piano", group(list(leaves))), (f'Iterazione {data["iteration"]:03}', group(focus))]
    for name in releases:
        groups.append((name, group([k for k, row in leaves.items() if row["release"] == name])))
    return groups, leaves, extra


def link(path, text):
    return f'<a href="{BASE}/{path}" rel="noreferrer">{escape(text)}</a>'


def render(data):
    groups, leaves, extra = summarize(data)
    tabs, sections = [], []
    for index, (name, g) in enumerate(groups):
        label = escape(name)
        pct = "—" if g["percent"] is None else f'{g["percent"]:.1f}%'.replace(".", ",")
        tabs.append(f'<a href="#g{index}">{label} <small>{g["done"]}/{g["total"]}</small></a>')
        cards = "".join(f'<div>{state}<b>{count}</b></div>' for state, count in g["counts"].items())
        missing = sum(v is None for v in g["waiting"].values())
        waiting = sum(bool(v) for v in g["waiting"].values())
        rows = []
        for key in g["keys"]:
            row = leaves[key]
            deps = g["waiting"].get(key, [])
            blocked = ("Da controllare" if deps is None else
                       " ".join(link(f"issues/{d}", f"#{d}") for d in deps) or "—")
            evidence = link(f"issues/{key}", "Cronologia")
            delivery = extra[key][2]
            if delivery:
                history = "".join(f"<li>{link(path, text)}</li>" for path, text in delivery.links)
                evidence += (f'<details class="delivery"><summary>{delivery.target} · {delivery.checks}<br>{delivery.status}</summary>'
                             f'<ol>{history}</ol></details>')
            elif row.get("revision"):
                evidence += " · " + link("commit/" + row["revision"], row["revision"][:7])
            state = row.get("state") or "Sconosciuto"
            if state == "DONE" and key in g["waiting"]:
                state += " · da verificare"
            issue = link(f"issues/{key}", f"#{key} {extra[key][0]}")
            rows.append(f'<tr><td>{issue}</td><td>{escape(row["release"])}</td><td>{state}</td>'
                        f'<td>{blocked}</td><td>{evidence}</td></tr>')
        sections.append(f"""<section id="g{index}"><header><h2>{label}</h2><strong>{pct}</strong></header>
<progress max="{max(g['total'],1)}" value="{g['done']}"></progress>
<p><b>{g['done']} / {g['total']}</b> accettate · {g['active']} in lavorazione · {g['remaining']} restanti</p>
<article>{cards}</article>
<p>{waiting} in attesa di prerequisiti · {missing} con dipendenze ignote · {g['unknown']} senza stato · {g['unverified']} DONE da verificare</p>
<details {'open' if index == 1 else ''}><summary>Attività e prove ({g['total']})</summary>
<div class="scroll"><table><thead><tr><th>Attività</th><th>Release</th><th>Stato</th>
<th>Prerequisiti in sospeso</th><th>Prove</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></details></section>""")
    template = Path(__file__).with_name("releases.html").read_text(encoding="utf-8")
    return template.format(date=data["date"], tabs="".join(tabs), sections="".join(sections))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    page = render(json.loads(args.snapshot.read_text(encoding="utf-8"), object_pairs_hook=unique_fields))
    with args.output.open("x", encoding="utf-8") as output:
        output.write(page)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        sys.exit("STOP invalid snapshot or output unavailable. Choose a new output file.")
