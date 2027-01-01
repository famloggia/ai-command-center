"""Read back one finalized receipt without exposing identifiers or counters."""
from acc.journal import digest
from acc.usage import SOURCE, counts, scope


def compare(history, session, thread, total):
    values = counts(total)
    rows = history.db.execute("""
        SELECT project, channel, input_count, output_count, cached, writes
        FROM token_receipts_v1 JOIN token_dates_v1 USING(source, receipt)
        WHERE source=? AND receipt=? AND unit='tokens'
          AND day BETWEEN date('now','-29 days') AND CURRENT_DATE
    """, (SOURCE, digest(SOURCE, thread))).fetchall()
    if rows != [(*scope(session), *values)]:
        raise ValueError("receipt mismatch")
    if None in values[:2]:
        return "UNAVAILABLE incomplete provider totals"
    return ("PASS one dated receipt matches final provider input and output"
            + (", cached input" if values[2] is not None else "")
            + (", cache writes" if values[3] is not None else ""))
