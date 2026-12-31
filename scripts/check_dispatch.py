"""Reopen the simulation across processes and render a public-safe local example."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from contracts.v1 import require

ROOT = Path(__file__).resolve().parents[1]


def demo(name):
    rows = []

    def step(label, events=None):
        create = events is None
        raw = ((ROOT / "tests/fixtures/dispatch.json").read_bytes() if create
               else json.dumps(dict(events=events)).encode())
        run = subprocess.run([sys.executable, "-m", "acc.dispatch", "--new" if create else "--resume", name],
                             cwd=ROOT, input=raw, capture_output=True, check=True)
        data = json.loads(run.stdout)
        require(data["mode"] == "simulation" and data["activation_authorized"] is False, "invalid mode")
        rows.append((label, data["states"]))
        return data

    initial = step("Prima assegnazione")
    job = initial["pending"]
    require(job["issue"] == 1 and initial["states"]["2"] == "dependencies", "premature start")
    recovered = step("Riapertura del registro", [])
    require(recovered["pending"] == job and not recovered["results"], "lost pending job")
    duplicate = step("Richiesta duplicata ignorata", [dict(seq=1, action="dispatch")])
    require(duplicate["results"][0]["result"] == "duplicate", "duplicate handoff")
    finish = dict(seq=2, action="finish", revision="a"*40, **job)
    check = step("Completamento tecnico", [finish, dict(seq=3, action="dispatch")])
    require(check["pending"] is None and check["states"]["1"] == "VERIFY", "unexpected dispatch")
    stale = step("Versione errata rifiutata", [dict(finish, seq=4, action="accept", revision="b"*40)])
    require(stale["results"][0]["result"] == "stale", "wrong revision")
    next_job = step("Accettazione simulata e passaggio", [dict(finish, seq=5, action="accept"),
                                                         dict(seq=6, action="dispatch")])["pending"]
    require(next_job["issue"] == 2 and next_job["correlation"] != job["correlation"], "invalid handoff")
    final = step("Secondo incarico da verificare", [dict(seq=7, action="finish", revision="c"*40, **next_job)])
    require(final["states"] == {"1": "DONE", "2": "VERIFY", "3": "unauthorized", "4": "unsupported"},
            "unexpected outcome")
    return rows


def render(rows):
    states = {"active": "In corso", "dependencies": "Attende il primo", "VERIFY": "Da verificare",
              "DONE": "Accettato", "unauthorized": "Non autorizzato", "unsupported": "Capacità assente"}
    body = "".join(f"<tr><th>{label}</th>" + "".join(f"<td>{states[row[str(n)]]}</td>"
                   for n in range(1, 5)) + "</tr>" for label, row in rows)
    return f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Assegnazioni · AI Command Center</title>
<style>body{{margin:0;background:#f3f6f7;color:#142f40;font:15px/1.5 system-ui}}
header{{background:#102838;color:#b1f5e4;padding:18px 5%;font-weight:600}}
main{{margin:auto;max-width:1120px;padding:12px 5% 40px}}h1{{margin-bottom:4px}}
div{{overflow:auto;background:white;border-radius:12px;border:1px solid #dce5ea;margin:24px 0}}
table{{width:100%;border-collapse:collapse;text-align:left;font-size:14px}}
th,td{{padding:14px;border-bottom:1px solid #e6edf0}}thead{{background:#e5edf1}}
tbody tr:hover{{background:#effbf7}}tbody td:nth-child(3){{font-weight:650;color:#076c60}}
</style><header>AI Command Center · R6 · Simulazione locale</header>
<main><h1>Assegnazione degli incarichi</h1>
<p>Il secondo incarico parte solo dopo l’accettazione della versione corretta del primo.</p>
<div><table><thead><tr><th>Passaggio</th><th>Incarico 1</th><th>Incarico 2</th>
<th>Incarico 3</th><th>Incarico 4</th></tr></thead><tbody>{body}</tbody></table></div>
<p>Ogni passaggio riapre lo stesso registro. La richiesta ripetuta non genera un secondo avvio.</p>
<p>Un solo posto simulato. Nessun agente avviato e nessuna modifica alle schede reali.</p></main></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        require(not args.output.exists(), "existing output")
        page = render(demo(args.name))
        with args.output.open("x", encoding="utf-8") as file:
            file.write(page)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        sys.exit("STOP check the demo and select a fresh journal and output name.")
