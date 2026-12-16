"""Opt-in, read-only Battery Passport probes. No automatic startup or app changes."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

BASE = "https://battery-passport-platform-lpu4.onrender.com"
CHECKS = {"api": "/health", "ethereum": "/blockchain/status", "postgresql": "/database/status"}
MAX_BODY = 16384

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def healthy(name, payload):
    if not isinstance(payload, dict):
        return False
    if name == "api":
        return payload.get("status") == "online"
    if name == "ethereum":
        return payload.get("connected") is True and payload.get("chain_id") == 11155111
    if name == "postgresql":
        return payload.get("connected") is True and payload.get("database") == "PostgreSQL"
    return False

def probe(name, opener=None):
    path = CHECKS[name]
    start = time.monotonic()
    code = None
    state = "unreachable"
    try:
        client = opener or build_opener(ProxyHandler({}), NoRedirect())
        with client.open(BASE + path, timeout=5) as response:
            code = response.status
            raw = response.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                state = "invalid_response"
            else:
                payload = json.loads(raw)
                state = "healthy" if code == 200 and healthy(name, payload) else "degraded"
    except HTTPError as exc:
        code = exc.code
        exc.close()
        state = "http_error"
    except (ValueError, UnicodeError):
        state = "invalid_response"
    except (OSError, URLError):
        state = "unreachable"
    return {"component": name, "state": state, "http_status": code,
            "latency_ms": round((time.monotonic() - start) * 1000, 2),
            "checked_at": time.time()}

def snapshot():
    return {"checks": [probe(name) for name in CHECKS]}

if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=2))
