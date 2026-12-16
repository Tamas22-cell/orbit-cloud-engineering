"""Opt-in, read-only Battery Passport probes. No automatic startup or app changes."""
import json
import math
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

BASE = "https://battery-passport-platform-lpu4.onrender.com"
CHECKS = {"api": "/health", "ethereum": "/blockchain/status", "postgresql": "/database/status", "ipfs": "/batteries/0x70fce3c006b501615123a7cd6451536c50fd47c1d30e8f43ed65bf522c6201b5"}
CHECKS["listener"] = "/listener/status"
CHECKS["digital_twin"] = "/digital-twin/simulate"
TWIN_INPUT = {"capacity_kwh":75,"soh_percent":90,"initial_soc_percent":80,
              "power_kw":20,"efficiency_percent":95,"ambient_c":25,
              "initial_temperature_c":25,"thermal_resistance_c_per_kw":1,
              "thermal_capacity_kwh_per_c":1,"duration_minutes":15}
CHECKS["predictive_maintenance"] = "/predictive-maintenance/assess"
MAINTENANCE_INPUT = {"soh_percent":65,"temperature_c":45,"cell_imbalance_mv":110,
                     "cycles":2100,"degradation_pct_per_100_cycles":3}
CHECKS["ipfs_lookup"] = CHECKS["ipfs"]
CHECKS["ipfs_metadata"] = "/ipfs/metadata/"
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
    if name == "digital_twin":
        soc = payload.get("final_soc_percent")
        temp = payload.get("final_temperature_c")
        return (type(soc) in (int,float) and math.isfinite(soc) and abs(soc - (80 - 5 / .95 / 67.5 * 100)) < .01
                and type(temp) in (int,float) and math.isfinite(temp) and 25 <= temp <= 27
                and isinstance(payload.get("points"), list) and len(payload["points"]) == 4)
    if name == "predictive_maintenance":
        factors = payload.get("factors")
        return (payload.get("score") == 85 and payload.get("priority") == "HIGH"
                and isinstance(factors, list) and len(factors) == 5
                and all(isinstance(f, dict) for f in factors)
                and [f.get("points") for f in factors] == [30,15,20,10,10])
    if name == "ipfs_lookup":
        return isinstance(payload.get("metadata_uri"), str) and bool(re.fullmatch(r"ipfs://[a-zA-Z0-9]{20,120}", payload["metadata_uri"]))
    if name in ("ipfs", "ipfs_metadata"):
        return all(key in payload for key in ("serial_number", "manufacturer", "chemistry", "capacity_wh", "manufactured_at"))
    return False

def probe(name, opener=None, metadata_uri=None):
    path = CHECKS[name]
    if name == "ipfs_metadata":
        if not isinstance(metadata_uri, str) or not re.fullmatch(r"ipfs://[a-zA-Z0-9]{20,120}", metadata_uri):
            return {"component":name,"state":"unreachable","http_status":None,"latency_ms":0,"checked_at":time.time()}
        path += metadata_uri[7:]
    start = time.monotonic()
    code = None
    state = "unreachable"
    try:
        client = opener or build_opener(ProxyHandler({}), NoRedirect())
        target = BASE + path
        if name == "digital_twin":
            target = Request(target, data=json.dumps(TWIN_INPUT).encode(),
                             headers={"Content-Type":"application/json"}, method="POST")
        if name == "predictive_maintenance":
            target = Request(target, data=json.dumps(MAINTENANCE_INPUT).encode(),
                             headers={"Content-Type":"application/json"}, method="POST")
        with client.open(target, timeout=35 if name == "ipfs_metadata" else 5) as response:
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
    result = {"component": name, "state": state, "http_status": code,
            "latency_ms": round((time.monotonic() - start) * 1000, 2),
            "checked_at": time.time()}
    if name == "ipfs_lookup" and state == "healthy":
        result["metadata_uri"] = payload["metadata_uri"]
    return result

def snapshot():
    rows = [probe(name) for name in CHECKS if name not in ("ipfs_lookup", "ipfs_metadata")]
    lookup = probe("ipfs_lookup")
    uri = lookup.pop("metadata_uri", None)
    rows.extend([lookup, probe("ipfs_metadata", metadata_uri=uri)])
    return {"checks": rows}

if __name__ == "__main__":
    print(json.dumps(snapshot(), indent=2))
