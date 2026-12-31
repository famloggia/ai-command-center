"""Render a read-only Italian lifecycle report from a validated rehearsal."""
import argparse
import sys
from html import escape
from pathlib import Path

from acc.lifecycle import rehearse

LABEL = dict(
    orchestrator="Orchestratore", developer="Sviluppatore", qa="QA", reviewer="Revisore",
    security="Sicurezza", devops="DevOps", start="Avvio", finish="Completamento",
    stop="Arresto", pause="Pausa", resume="Ripresa", reassign="Nuovo incarico",
    idle="In attesa", running="In corso", paused="In pausa", stopped="Fermato",
    failed="Avvio fallito", finished="Concluso", started="Avviato", resumed="Ripreso",
    reassigned="Riassegnato", launch_failed="Avvio fallito", unsupported="Comando non supportato",
    parent_inactive="Responsabile inattivo", already_active="Già attivo", inactive="Inattivo",
    requires_running="Serve attività in corso", requires_pause="Serve pausa",
    child_active="Ruolo subordinato attivo", task_busy="Incarico già assegnato",
    new="Mai aperta", closed="Chiusa", ready="Pronta",
)


def table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>"
                   for row in rows)
    return f"<div><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def render(raw):
    report = rehearse(raw)
    pending = report["cleanup_pending"]
    status = "Sessioni ancora aperte nei ruoli " + ", ".join(map(str, pending)) if pending else (
        "Nessuna sessione aperta")
    members = table(["Ruolo", "Responsabile", "Stato", "Sessione", "Comandi supportati"], (
        (str(m["slot"]) + " · " + LABEL[m["role"]], m["parent"] or "—", LABEL[m["state"]],
         LABEL[m["session"]], " · ".join(LABEL[c] for c in m["controls"])) for m in report["members"]))
    events = table(["Passo", "Ruolo", "Comando", "Incarico richiesto", "Esito", "Stato", "Sessione"], (
        (e["sequence"], e["slot"], LABEL[e["action"]], e["requested_task"] or "—",
         LABEL[e["result"]], LABEL[e["after"]], LABEL[e["session"]]) for e in report["evidence"]))
    return f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Ciclo di vita · AI Command Center</title>
<style>
body{{margin:0;background:#f3f6f7;color:#142f40;font:15px/1.5 system-ui}}
header{{background:#102838;color:#b1f5e4;padding:18px 5%;font-weight:600}}
main{{margin:auto;max-width:1150px;padding:12px 5% 40px}}h1{{margin-bottom:4px}}
h2{{font-size:19px;margin:26px 0 10px}}strong{{color:#076c60}}
div{{overflow:auto;background:white;border-radius:12px;border:1px solid #dce5ea}}
table{{width:100%;border-collapse:collapse;text-align:left;font-size:14px}}
th,td{{padding:11px 14px;border-bottom:1px solid #e6edf0}}th{{background:#e5edf1}}
tbody tr:hover{{background:#effbf7}}td:first-child{{font-weight:650}}
</style><header>AI Command Center · Simulazione locale</header>
<main><h1>Ciclo di vita del team</h1><strong>{status}</strong>
<p>I numeri identificano i ruoli nel piano. Nessun agente reale è stato avviato.</p>
<h2>Stato finale</h2>{members}<h2>Registro delle operazioni</h2>{events}
<p>Durante una pausa la sessione rimane aperta e l’incarico resta riservato.</p></main></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    try:
        page = render(sys.stdin.buffer.read())
        with parser.parse_args().output.open("x", encoding="utf-8") as file:
            file.write(page)
    except (ValueError, KeyError, TypeError, RecursionError, RuntimeError, OverflowError, OSError):
        sys.exit("STOP check the rehearsal and choose a new output file.")
