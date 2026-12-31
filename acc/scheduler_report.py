"""Generate an offline, read-only schedule from a validated event log."""
import argparse
import sys
from pathlib import Path

from acc.scheduler import replay

ACTIONS = dict(submit="Richiesta", dispatch="Assegnazione", pressure="Disponibilità",
               finish="Conclusione", fail="Errore")
RESULTS = dict(queued="In coda", duplicate="Già registrato", ineligible="Fuori limite",
               backpressure="Rinviato al mittente", pressure="Nuovi avvii sospesi",
               concurrency="Posti occupati", project_limit="Limite del progetto",
               resources="In attesa di risorse", drained="Coda esaurita",
               paused="Pausa", available="Ripresa", stale="Risposta tardiva ignorata",
               retry_queued="Nuovo tentativo in coda", finished="Completato", failed="Fallito")


def render(raw):
    report = replay(raw)
    limits = report["limits"]
    rows = []
    for i, step in enumerate(report["history"], 1):
        job = step["job"]
        action = ACTIONS[step["action"]] + (f" · {job}" if job else "")
        starts = ", ".join(f'P{j["project"]} · {j["job"]} (#{j["attempt"]})' for j in step["started"])
        result = RESULTS[step["result"]]
        cells = [i, action, starts or "—", result, step["waiting"], step["active"], step["cpu"], step["mib"]]
        rows.append("<tr>" + "".join(f"<td>{value}</td>" for value in cells) + "</tr>")
    finished = list(report["closed"].values()).count("finished")
    return f"""<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Coda di lavoro · AI Command Center</title>
<style>
body{{margin:0;background:#f3f6f7;color:#142f40;font:15px/1.5 system-ui}}
header{{background:#102838;color:#b1f5e4;padding:18px 5%;font-weight:600}}
main{{margin:auto;max-width:1120px;padding:12px 5% 40px}}h1{{margin-bottom:4px}}
section{{display:flex;flex-wrap:wrap;gap:14px;margin:20px 0}}
article,div{{background:white;border-radius:12px;border:1px solid #dce5ea}}
article{{flex:1;padding:12px 18px;min-width:120px}}b{{display:block;font-size:26px;color:#076c60}}
div{{overflow:auto}}table{{width:100%;border-collapse:collapse;text-align:left;font-size:14px}}
th,td{{padding:10px 12px;border-bottom:1px solid #e6edf0}}th{{background:#e5edf1}}
tbody tr:hover{{background:#effbf7}}td:nth-child(3){{font-weight:650;color:#076c60}}
</style><header>AI Command Center · R6 · Simulazione locale</header>
<main><h1>Coda di lavoro</h1>
<p>Capacità totale di {limits['capacity']} incarichi · {limits['cpu']} unità CPU · {limits['mib']} MiB.
Nessun agente reale avviato.</p>
<section><article>Completati<b>{finished}</b></article>
<article>Falliti<b>{len(report['closed']) - finished}</b></article>
<article>In attesa alla fine<b>{len(report['waiting'])}</b></article>
<article>Picco simultaneo<b>{report['peak']} / {limits['concurrency']}</b></article></section>
<p>Gli avvii indicano progetto, incarico e numero del tentativo. Ogni riga mostra lo stato dopo l’evento.</p>
<div><table><thead><tr><th>Passo</th><th>Evento</th><th>Avvii</th><th>Esito</th>
<th>In coda</th><th>Attivi</th><th>CPU</th><th>MiB</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div></main></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        page = render(sys.stdin.buffer.read())
        with args.output.open("x", encoding="utf-8") as file:
            file.write(page)
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError, OSError):
        sys.exit("STOP check the scenario and choose a new output file.")
