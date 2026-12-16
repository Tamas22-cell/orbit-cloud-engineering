import asyncio
import unittest
from unittest.mock import patch
import orbit_battery

async def request(path, method="GET"):
    messages = []
    received = False
    async def receive():
        nonlocal received
        if not received:
            received = True
            return {"type":"http.request","body":b"","more_body":False}
        await asyncio.Event().wait()
    async def send(message):
        messages.append(message)
    await orbit_battery.app({"type":"http","asgi":{"version":"3.0","spec_version":"2.4"},
        "http_version":"1.1","method":method,"scheme":"http","path":path,
        "raw_path":path.encode(),"query_string":b"","root_path":"",
        "headers":[],"client":("127.0.0.1",12345),"server":("localhost",8787)},receive,send)
    status = next(m["status"] for m in messages if m["type"]=="http.response.start")
    body = b"".join(m.get("body",b"") for m in messages if m["type"]=="http.response.body")
    return status, body

class IntegrationTests(unittest.TestCase):
    def test_original_health(self):
        self.assertEqual(asyncio.run(request("/health")), (200,b"ok"))

    def test_disabled(self):
        with patch.object(orbit_battery,"enabled",False):
            self.assertEqual(asyncio.run(request("/battery/"))[0],404)

    def test_reject_write(self):
        with patch.object(orbit_battery,"enabled",True):
            self.assertEqual(asyncio.run(request("/battery/api/battery","POST"))[0],404)

if __name__ == "__main__":
    unittest.main()
