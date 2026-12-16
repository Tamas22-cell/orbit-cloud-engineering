"""Independent opt-in monitoring history; never touches Orbit probe storage."""
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from battery_monitor import snapshot, CHECKS

class History:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS battery_checks (component TEXT, state TEXT, http_status INTEGER, latency_ms REAL, checked_at REAL)")
            db.execute("CREATE INDEX IF NOT EXISTS battery_time ON battery_checks(checked_at)")

    def collect(self):
        rows = snapshot()["checks"]
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany("INSERT INTO battery_checks VALUES (:component,:state,:http_status,:latency_ms,:checked_at)", rows)
            db.execute("DELETE FROM battery_checks WHERE checked_at < ?", (time.time()-86400,))
        return rows

    def report(self):
        now = time.time()
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = [dict(row) for row in db.execute("SELECT * FROM battery_checks WHERE checked_at >= ? ORDER BY checked_at", (now-86400,))]
        result = []
        for name in CHECKS:
            samples = [row for row in rows if row["component"] == name]
            last = samples[-1] if samples else None
            good = [row for row in samples if row["state"] == "healthy"]
            result.append({"component": name, "latest": last,
                           "stale": last is None or now-last["checked_at"] > 360,
                           "samples": len(samples),
                           "history": [{"checked_at": row["checked_at"], "latency_ms": row["latency_ms"], "state": row["state"]} for row in samples],
                           "success_percent": round(100*len(good)/len(samples), 2) if samples else None})
        return {"components": result, "asof": now}
