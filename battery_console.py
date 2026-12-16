"""Run separately with uvicorn battery_console:app --host 127.0.0.1 --port 8788."""
import asyncio
import os
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from battery_history import History
from battery_incidents import diagnose, analyze, alerts

log = logging.getLogger(__name__)

async def collect(history):
    while True:
        try:
            await asyncio.to_thread(history.collect)
        except Exception:
            log.exception("Battery monitoring collection failed")
        await asyncio.sleep(300)

@asynccontextmanager
async def lifespan(app):
    dsn = os.getenv("BATTERY_MONITOR_DATABASE_URL")
    if dsn:
        from battery_postgres import PostgresHistory
        app.state.history = await asyncio.to_thread(PostgresHistory, dsn)
    else:
        app.state.history = History(os.getenv("BATTERY_MONITOR_DB", "data/battery-monitor.db"))
    task = asyncio.create_task(collect(app.state.history))
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

@app.get("/api/battery")
def report():
    data = app.state.history.report()
    data['incidents'] = diagnose(data)
    data['analysis'] = analyze(data, data['incidents'])
    data['alerts'] = alerts(data, data['incidents'])
    return data

@app.get("/")
def index():
    return FileResponse(Path(__file__).with_name("battery_console.html"), headers={"Cache-Control":"no-store"})

@app.get("/battery-console.js")
def script():
    return FileResponse(Path(__file__).with_name("battery_console.js"), media_type="application/javascript")
