"""Fixed numeric schema shared by retention, exports and local readers."""
from dataclasses import dataclass, field
from datetime import date
import json


def exists(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                      (name,)).fetchone() is not None


def day_key(value):
    if type(value) is not str or date.fromisoformat(value).isoformat() != value:
        raise ValueError("invalid UTC day")
    return value


@dataclass
class Totals:
    receipts: int = 0
    events: int = 0
    known: list = field(default_factory=lambda: [0] * 4)
    sums: list = field(default_factory=lambda: [0] * 4)

    def add(self, values):
        self.receipts += 1
        for i, value in enumerate(values):
            if value is not None:
                if type(value) is not int or value < 0:
                    raise ValueError("invalid count")
                self.known[i] += 1
                self.sums[i] += value

    def merge(self, other):
        self.receipts += other.receipts
        self.events += other.events
        for i in range(4):
            self.known[i] += other.known[i]
            self.sums[i] += other.sums[i]

    def pack(self):
        return json.dumps([self.receipts, self.events, *self.known, *self.sums])

    @classmethod
    def unpack(cls, payload):
        data = json.loads(payload)
        if (type(data) is not list or len(data) != 10 or
                any(type(v) is not int or v < 0 for v in data) or
                any(n > data[0] or (not n and v) for n, v in zip(data[2:6], data[6:]))):
            raise ValueError("invalid archived counters")
        return cls(data[0], data[1], data[2:6], data[6:])


def archived(db, project, channel=None):
    if not exists(db, "telemetry_daily_v1"):
        return
    query = "SELECT day, counters FROM telemetry_daily_v1 WHERE project=?"
    params = [project]
    if channel is not None:
        query += " AND channel=?"
        params.append(channel)
    for day, counters in db.execute(query, params):
        yield day_key(day), Totals.unpack(counters)
