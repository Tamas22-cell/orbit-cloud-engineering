"""Optional PostgreSQL storage. Requires a dedicated monitoring database and psycopg."""
import time
from battery_monitor import snapshot, CHECKS

class PostgresHistory:
    def __init__(self, dsn):
        import psycopg
        self.connect = psycopg.connect
        self.dsn = dsn
        with self.connect(self.dsn, connect_timeout=5) as db:
            db.execute("CREATE TABLE IF NOT EXISTS orbit_battery_checks (component TEXT NOT NULL, state TEXT NOT NULL, http_status INTEGER, latency_ms DOUBLE PRECISION NOT NULL, checked_at DOUBLE PRECISION NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS orbit_battery_time ON orbit_battery_checks(checked_at)")

    def collect(self):
        rows = snapshot()["checks"]
        with self.connect(self.dsn, connect_timeout=5) as db:
            with db.cursor() as cur:
                cur.executemany("INSERT INTO orbit_battery_checks VALUES (%(component)s,%(state)s,%(http_status)s,%(latency_ms)s,%(checked_at)s)", rows)
                cur.execute("DELETE FROM orbit_battery_checks WHERE checked_at < %s", (time.time()-86400,))
        return rows

    def report(self):
        from psycopg.rows import dict_row
        now = time.time()
        with self.connect(self.dsn, connect_timeout=5, row_factory=dict_row) as db:
            rows = db.execute("SELECT * FROM orbit_battery_checks WHERE checked_at >= %s ORDER BY checked_at", (now-86400,)).fetchall()
        result = []
        for name in CHECKS:
            samples = [row for row in rows if row["component"] == name]
            last = samples[-1] if samples else None
            good = sum(row["state"] == "healthy" for row in samples)
            result.append({"component": name, "latest": last,
                           "stale": last is None or now-last["checked_at"] > 360,
                           "samples": len(samples),
                           "history": [{"checked_at": row["checked_at"], "latency_ms": row["latency_ms"], "state": row["state"]} for row in samples],
                           "success_percent": round(100*good/len(samples), 2) if samples else None})
        return {"components": result, "asof": now}
