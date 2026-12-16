"""Optional entrypoint; original Orbit app and its middleware remain unchanged."""
import os
import logging
from app import app as orbit
from battery_console import app as battery
from contextlib import asynccontextmanager, AsyncExitStack
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse, HTMLResponse
from pathlib import Path

enabled = os.getenv("ORBIT_BATTERY_ENABLED") == "1"

@asynccontextmanager
async def lifespan(app):
    async with orbit.router.lifespan_context(orbit):
        async with AsyncExitStack() as stack:
            app.state.battery_ready = False
            if enabled:
                try:
                    await stack.enter_async_context(battery.router.lifespan_context(battery))
                    app.state.battery_ready = True
                except Exception:
                    logging.getLogger(__name__).error('Battery startup failed; Orbit remains available')
            yield

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

@app.middleware("http")
async def restrict_battery(request, call_next):
    if request.url.path.startswith("/battery/"):
        if not enabled or request.method not in {"GET", "HEAD"} or request.url.path not in {"/battery/", "/battery/api/battery", "/battery/battery-console.js"}:
            return PlainTextResponse("Not found", status_code=404)
        if request.url.path == '/battery/api/battery' and not getattr(app.state, 'battery_ready', False):
            return PlainTextResponse('Battery monitoring unavailable', status_code=503)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        return response
    return await call_next(request)

if enabled:
    @app.get("/")
    def integrated_index():
        html = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
        html = html.replace('<div class="row">', '<div class="row"><a href="/battery/">Battery Monitoring</a>', 1)
        return HTMLResponse(html, headers={
            "Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
            "X-Frame-Options":"DENY", "Referrer-Policy":"no-referrer",
            "Permissions-Policy":"camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self' https://api.github.com; form-action 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        })
    app.mount("/battery", battery)
app.mount("/", orbit)
