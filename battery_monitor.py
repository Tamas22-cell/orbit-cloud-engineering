"""Opt-in, read-only Battery Passport probes. No automatic startup or app changes."""
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

BASE = "https://battery-passport-platform-lpu4.onrender.com"
CHECKS = {"api": "/health", "ethereum": "/blockchain/status", "postgresql": "/database/status", "ipfs": "/batteries/0x70fce3c006b501615123a7cd6451536c50fd47c1d30e8f43ed65bf522c6201b5"}
CHECKS["listener"] = "/listener/status"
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
    if name == "listener":
        lag = payload.get("lag_blocks")
        age = payload.get("checkpoint_age_seconds")
        return (payload.get("status") == "caught_up" and type(lag) is int
                and 0 <= lag <= 12 and type(age) in (int, float) and 0 <= age <= 300)
    if name == "ipfs":
        return all(key in payload for key in ("serial_number", "manufacturer", "chemistry", "capacity_wh", "manufactured_at"))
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
                if name == "ipfs":
                    uri = payload.get("metadata_uri", "") if isinstance(payload, dict) else ""
                    if not isinstance(uri, str) or not re.fullmatch(r"ipfs://[a-zA-Z0-9]{20,120}", uri):
                        raise ValueError("Invalid metadata URI")
                    code = None  # The first response is not the IPFS response.
                    with client.open(BASE + "/ipfs/metadata/" + uri[7:], timeout=35) as metadata:
                        code = metadata.status
                        raw = metadata.read(MAX_BODY + 1)
                        if len(raw) > MAX_BODY:
                            raise ValueError("Oversized metadata")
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
