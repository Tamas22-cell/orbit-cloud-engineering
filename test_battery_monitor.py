import io
import json
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError, URLError
from battery_monitor import BASE, CHECKS, healthy, probe, MAX_BODY

class Response(io.BytesIO):
    status = 200

class BatteryMonitorTests(unittest.TestCase):
    def test_contracts(self):
        self.assertTrue(healthy("api", {"status": "online"}))
        self.assertTrue(healthy("ethereum", {"connected": True, "chain_id": 11155111}))
        self.assertFalse(healthy("ethereum", {"connected": True, "chain_id": 1}))
        self.assertTrue(healthy("postgresql", {"connected": True, "database": "PostgreSQL"}))
        self.assertFalse(healthy("postgresql", {"connected": False}))
        self.assertFalse(healthy("api", []))

    def test_listener(self):
        for status, lag, age, expected in [("caught_up", 2, 15, "healthy"), ("lagging", 20, 15, "degraded"), ("caught_up", 0, 301, "degraded"), ("waiting", None, None, "degraded")]:
            opener = Mock()
            opener.open.return_value = Response(json.dumps(dict(status=status, lag_blocks=lag, checkpoint_age_seconds=age)).encode())
            self.assertEqual(probe("listener", opener)["state"], expected)
            opener.open.assert_called_once_with(BASE + "/listener/status", timeout=5)

    def test_digital_twin(self):
        opener = Mock()
        payload = {"final_soc_percent":80 - 5 / .95 / 67.5 * 100,
                   "final_temperature_c":25.2,"points":[{}, {}, {}, {}]}
        opener.open.return_value = Response(json.dumps(payload).encode())
        self.assertEqual(probe("digital_twin", opener)["state"], "healthy")
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, BASE + "/digital-twin/simulate")
        payload["final_soc_percent"] = 99
        self.assertFalse(healthy("digital_twin", payload))

    def test_predictive_maintenance(self):
        opener = Mock()
        payload = {"score":85,"priority":"HIGH","factors":[{"points":p} for p in [30,15,20,10,10]]}
        opener.open.return_value = Response(json.dumps(payload).encode())
        self.assertEqual(probe("predictive_maintenance", opener)["state"], "healthy")
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.full_url, BASE + "/predictive-maintenance/assess")
        payload["priority"] = "ROUTINE"
        self.assertFalse(healthy("predictive_maintenance", payload))

    def test_success(self):
        opener = Mock()
        opener.open.return_value = Response(json.dumps({"status": "online"}).encode())
        result = probe("api", opener)
        self.assertEqual(result["state"], "healthy")
        opener.open.assert_called_once_with(BASE + CHECKS["api"], timeout=5)

    def test_ipfs(self):
        opener = Mock()
        cid = "Qm" + "a" * 44
        metadata = dict(serial_number="demo", manufacturer="demo", chemistry="LFP", capacity_wh=100, manufactured_at=1)
        opener.open.side_effect = [Response(json.dumps({"metadata_uri": "ipfs://" + cid}).encode()), Response(json.dumps(metadata).encode())]
        self.assertEqual(probe("ipfs", opener)["state"], "healthy")
        opener.open.assert_called_with(BASE + "/ipfs/metadata/" + cid, timeout=35)
        opener.open.side_effect = [Response(json.dumps({"metadata_uri": "ipfs://" + cid}).encode()), TimeoutError("gateway timeout")]
        result = probe("ipfs", opener)
        self.assertEqual(result["state"], "unreachable")
        self.assertIsNone(result["http_status"])
        opener.open.side_effect = [Response(b'{"metadata_uri":"https://example.com"}')]
        self.assertEqual(probe("ipfs", opener)["state"], "invalid_response")

    def test_ipfs_diagnostics(self):
        opener = Mock()
        cid = "Qm" + "a" * 44
        opener.open.return_value = Response(json.dumps({"metadata_uri":"ipfs://" + cid}).encode())
        lookup = probe("ipfs_lookup", opener)
        self.assertEqual(lookup["state"], "healthy")
        metadata = dict(serial_number="demo", manufacturer="demo", chemistry="LFP", capacity_wh=100, manufactured_at=1)
        opener.open.return_value = Response(json.dumps(metadata).encode())
        self.assertEqual(probe("ipfs_metadata", opener, lookup["metadata_uri"])["state"], "healthy")
        opener.open.assert_called_with(BASE + "/ipfs/metadata/" + cid, timeout=35)
        self.assertEqual(probe("ipfs_metadata", opener)["state"], "unreachable")

    def test_invalid(self):
        for body in (b"not json", b"x" * (MAX_BODY + 1)):
            opener = Mock()
            opener.open.return_value = Response(body)
            self.assertEqual(probe("api", opener)["state"], "invalid_response")

    def test_errors(self):
        opener = Mock()
        opener.open.side_effect = URLError("offline")
        self.assertEqual(probe("api", opener)["state"], "unreachable")
        opener.open.side_effect = HTTPError(BASE, 503, "unavailable", {}, io.BytesIO())
        self.assertEqual(probe("api", opener)["http_status"], 503)

    def test_unknown_target(self):
        with self.assertRaises(KeyError):
            probe("https://example.com")

if __name__ == "__main__":
    unittest.main()
