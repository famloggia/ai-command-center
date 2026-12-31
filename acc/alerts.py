"""Local advisory thresholds. No quota, billing or dispatch decisions."""
import math
from datetime import datetime, timezone

WORKER_SECONDS = 60
CPU_PERCENT = 90
RSS_MIB = 512
FREE_PERCENT = 10


def usage_alerts(measured, trend, undated):
    messages = []
    if undated:
        messages.append(f"Ricevute senza data escluse dal periodo · {undated}")
    if not measured["count"]:
        return messages + ["Nessuna misura nel periodo. Verifica la sorgente o amplia il periodo."]
    if measured["total"] is None:
        messages.append("Totale incompleto. I valori parziali indicano solo i token noti.")
    if not any(row["count"] for row in trend[-2:]):
        messages.append("Nessuna ricevuta misurata oggi o ieri (UTC). Verifica l’ultima attività.")
    today = trend[-1]["total"]
    prior = sorted(int(r["total"]) for r in trend[:-1] if r["total"] is not None)
    if today is not None and len(prior) >= 3:
        # Twice the median, using integers even above JavaScript's safe range.
        threshold = prior[(len(prior) - 1) // 2] + prior[len(prior) // 2]
        if threshold > 0 and int(today) >= threshold:
            messages.append("I token di oggi sono almeno il doppio della mediana dei giorni precedenti con dati completi.")
    return messages


def worker_alerts(worker, now):
    if worker is None:
        return []
    try:
        stamp = datetime.fromisoformat(worker["observed"])
        if stamp.tzinfo != timezone.utc or stamp > now:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return ["Orario della rilevazione non valido. Aggiorna i dati."]
    if (now - stamp).total_seconds() >= WORKER_SECONDS:
        return ["Rilevazione delle risorse scaduta. Premi Aggiorna."]
    messages = []
    active = worker.get("active_processes")
    if type(active) is not int or active not in (0, 1):
        messages.append("Stato del processo non disponibile.")
    elif not active:
        messages.append("Il processo monitorato è terminato.")
    else:
        cpu = worker.get("cpu_percent")
        if type(cpu) not in (int, float) or not math.isfinite(cpu) or cpu < 0:
            messages.append("Misura CPU non disponibile.")
        elif cpu >= CPU_PERCENT:
            messages.append(f"CPU del processo pari o superiore al {CPU_PERCENT}%.")
        rss = worker.get("rss_bytes")
        if type(rss) is not int or rss < 0:
            messages.append("Misura della memoria non disponibile.")
        elif rss >= RSS_MIB * 2**20:
            messages.append(f"Memoria residente del processo di almeno {RSS_MIB} MiB.")
    free, total = worker.get("disk_free_bytes"), worker.get("disk_total_bytes")
    if type(total) is not int or type(free) is not int or not 0 <= free <= total or total <= 0:
        messages.append("Spazio libero su disco non disponibile.")
    elif free * 100 <= total * FREE_PERCENT:
        messages.append(f"Spazio libero su disco pari o inferiore al {FREE_PERCENT}%.")
    return messages
