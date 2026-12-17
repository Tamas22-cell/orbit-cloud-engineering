import asyncio
import os
import unittest
from unittest.mock import patch

import app as orbit


async def request(token=None, method="GET"):
    messages = []
    received = False
    async def receive():
        nonlocal received
        if not received:
            received = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await asyncio.Event().wait()
    async def send(message):
        messages.append(message)
    headers = [] if token is None else [(b"authorization", ("Bearer " + token).encode())]
    await orbit.app({
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1", "method": method, "scheme": "http",
        "path": "/metrics", "raw_path": b"/metrics", "query_string": b"",
        "root_path": "", "headers": headers, "client": ("127.0.0.1", 12345),
        "server": ("localhost", 8787),
    }, receive, send)
    return (
        next(m["status"] for m in messages if m["type"] == "http.response.start"),
        b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body"),
    )


class CloudMetricsTests(unittest.TestCase):
    def test_metrics_authentication(self):
        with patch.object(orbit, "PUBLIC", True), patch.object(
            orbit, "report", return_value={"insight": {"failed": 0}, "stale": False, "count": 1, "history": []}
        ), patch.dict(os.environ, {"ORBIT_METRICS_TOKEN": ""}):
            self.assertEqual(asyncio.run(request())[0], 404)
            os.environ["ORBIT_METRICS_TOKEN"] = "test-only-token"
            self.assertEqual(asyncio.run(request())[0], 404)
            self.assertEqual(asyncio.run(request("wrong"))[0], 404)
            status, body = asyncio.run(request("test-only-token"))
            self.assertEqual(status, 200)
            self.assertIn(b"cloud_samples 1", body)
            self.assertEqual(asyncio.run(request("test-only-token", "POST"))[0], 404)
