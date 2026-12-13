"""Single-worker Cloud Engineering console. No user-provided probe URLs."""

import asyncio
import math
import os
import sqlite3
import threading
import time
from contextlib import asynccontextmanager, closing, nullcontext
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from assistant_local import explain
from insights import diagnose, operations, simulate
from posture import audit
from telemetry import configure

DB = Path(os.getenv("CLOUD_DB", "data/probes.db"))
INTERVAL = 15
PORT = 8787
PUBLIC = os.getenv("ORBIT_PUBLIC") == "1" or bool(os.getenv("RENDER"))


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def initialize():
    DB.parent.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(DB)) as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS probes(id INTEGER PRIMARY KEY, ts REAL, code INTEGER, ms REAL, cpu REAL, ram REAL)"
        )


def probe():
    start = time.perf_counter()
    try:
        opener = build_opener(ProxyHandler({}), DirectOnly())
        with opener.open(f"http://127.0.0.1:{PORT}/health", timeout=3) as response:
            code = response.status if response.read(64) == b"ok" else 502
    except HTTPError as exc:
        code = exc.code
        exc.close()
    except OSError:
        code = 0
    return code, round((time.perf_counter() - start) * 1000, 3)


def record(code, ms, cpu, ram):
    now = time.time()
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute(
            "INSERT INTO probes(ts,code,ms,cpu,ram) VALUES (?,?,?,?,?)",
            (now, code, ms, cpu, ram),
        )
        con.execute("DELETE FROM probes WHERE ts < ?", (now - 86400,))


def report():
    with closing(sqlite3.connect(DB)) as con:
        con.row_factory = sqlite3.Row
        rows = [
            dict(r)
            for r in con.execute(
                "SELECT * FROM probes WHERE ts >= ? ORDER BY id", (time.time() - 86400,)
            )
        ]
    now = time.time()
    latencies = sorted(r["ms"] for r in rows if r["code"] == 200)
    return {
        "count": len(rows),
        "asof": now,
        "operations": operations(rows, now),
        "insight": diagnose(
            rows, not rows or time.time() - rows[-1]["ts"] > INTERVAL * 3
        ),
        "tracing": bool(os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")),
        "public": PUBLIC,
        "ai": not PUBLIC and bool(os.getenv("ORBIT_OLLAMA_MODEL")),
        "history": rows[-120:],
        "success": round(100 * len(latencies) / len(rows), 3) if rows else None,
        "p95": latencies[math.ceil(0.95 * len(latencies)) - 1] if latencies else None,
        "stale": not rows or time.time() - rows[-1]["ts"] > INTERVAL * 3,
    }


async def collect():
    proc = psutil.Process()
    proc.cpu_percent()
    await asyncio.sleep(1)
    while True:
        code, ms = await asyncio.to_thread(probe)
        await asyncio.to_thread(
            record,
            code,
            ms,
            proc.cpu_percent(),
            round(proc.memory_info().rss / 1048576, 2),
        )
        await asyncio.sleep(INTERVAL)


@asynccontextmanager
async def lifespan(app):
    initialize()
    app.state.provider = configure()
    task = asyncio.create_task(collect())
    app.state.collector = task
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        if app.state.provider:
            await asyncio.to_thread(app.state.provider.shutdown)


app = FastAPI(
    lifespan=lifespan,
    docs_url=None if PUBLIC else "/docs",
    redoc_url=None if PUBLIC else "/redoc",
    openapi_url=None if PUBLIC else "/openapi.json",
)


lock = threading.Lock()
status_lock = threading.Lock()
cache = {}


@app.middleware("http")
async def instrument(request: Request, call_next):
    if PUBLIC and (
        request.method not in {"GET", "HEAD"}
        or request.url.path
        not in {
            "/",
            "/console.js",
            "/console.css",
            "/health",
            "/ready",
            "/api/status",
            "/api/configuration",
            "/api/scenario/timeout",
            "/api/scenario/latency",
            "/api/scenario/cpu",
            "/api/scenario/memory",
        }
    ):
        return PlainTextResponse("Not found", status_code=404)
    provider = getattr(app.state, "provider", None)
    ctx = (
        provider.get_tracer("orbit").start_as_current_span(
            "orbit.request", record_exception=False, set_status_on_exception=False
        )
        if provider
        else nullcontext()
    )
    with ctx as span:
        response = await call_next(request)
        if span:
            route = getattr(request.scope.get("route"), "path", "unknown")
            span.update_name(request.method + " " + route)
            span.set_attribute("http.response.status_code", response.status_code)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        if PUBLIC:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self' https://api.github.com; form-action 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
            )
        return response


@app.get("/api/configuration")
@lru_cache(maxsize=1)
def configuration():
    return audit()


@app.get("/api/scenario/{kind}")
def scenario(kind: Literal["cpu", "memory", "timeout", "latency"]):
    return simulate(kind)


@app.post("/api/explain")
def explain_incident(request: Request):
    if (
        request.headers.get("X-Orbit-Local") != "1"
        or not request.client
        or request.client.host not in ("127.0.0.1", "::1")
    ):
        raise HTTPException(403, "Local requests only")
    if not os.getenv("ORBIT_OLLAMA_MODEL"):
        raise HTTPException(409, "Local model disabled")
    if not lock.acquire(False):
        raise HTTPException(429, "Busy")
    try:
        notes = report()["insight"]["alerts"]
        return {"summary": explain(notes) if notes else "No active alerts to explain."}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Local model unavailable") from exc
    finally:
        lock.release()


@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/console.css", include_in_schema=False)
def styles():
    return FileResponse(Path(__file__).with_name("console.css"), media_type="text/css")


@app.get("/console.js", include_in_schema=False)
def script():
    return FileResponse(
        Path(__file__).with_name("console.js"), media_type="application/javascript"
    )


@app.get("/health")
def health():
    return PlainTextResponse("ok")


@app.get("/ready")
def ready():
    ok = not app.state.collector.done() and not status()["stale"]
    return PlainTextResponse(
        "ready" if ok else "waiting", status_code=200 if ok else 503
    )


@app.get("/api/status")
def status():
    if not PUBLIC:
        return report()
    with status_lock:
        now = time.monotonic()
        if now >= cache.get("until", 0):
            cache.update(until=now + 3, data=report())
        return cache["data"]


@app.get("/metrics")
def metrics():
    data = report()
    values = {
        "failed_probes": data["insight"]["failed"],
        "fresh": int(not data["stale"]),
        "samples": data["count"],
    }
    if data["history"]:
        last = data["history"][-1]
        values.update(
            up=int(last["code"] == 200 and not data["stale"]),
            latency_ms=last["ms"],
            cpu_percent=last["cpu"],
            rss_mib=last["ram"],
            success_percent=data["success"],
        )
    return PlainTextResponse(
        "".join(f"# TYPE cloud_{k} gauge\ncloud_{k} {v}\n" for k, v in values.items()),
        media_type="text/plain; version=0.0.4",
    )


if __name__ == "__main__":
    import uvicorn

    if os.name == "nt":
        import threading
        import webbrowser

        threading.Timer(2, webbrowser.open, args=["http://127.0.0.1:8787"]).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, access_log=False)
