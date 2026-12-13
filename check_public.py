"""Run against the local public-mode server or a deployed HTTPS demo."""

import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen

base = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8787"
for path in [
    "/",
    "/console.css",
    "/console.js",
    "/health",
    "/ready",
    "/api/status",
    "/api/configuration",
    "/api/scenario/cpu",
]:
    with urlopen(base + path, timeout=60) as res:
        assert res.status == 200
        data = res.read()
        if path == "/":
            assert b"Live cloud demo" in data
            assert res.headers.get("Content-Security-Policy")
        if path == "/api/status":
            report = json.loads(data)
            assert report["public"] and not report["ai"] and report["count"] > 0
        if path == "/api/configuration":
            checks = json.loads(data)["checks"]
            assert len(checks) == 7 and all(checks.values())
        print(path, "OK")
for path in ["/docs", "/openapi.json", "/metrics", "/api/explain"]:
    try:
        with urlopen(
            Request(base + path, method="POST" if path == "/api/explain" else "GET"),
            timeout=15,
        ):
            raise AssertionError(path)
    except HTTPError as exc:
        assert exc.code == 404
        print(path, "restricted")
