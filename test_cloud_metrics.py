import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import app as orbit


class CloudMetricsTests(unittest.TestCase):
    def test_metrics_authentication(self):
        with patch.object(orbit, "PUBLIC", True), patch.object(
            orbit, "report", return_value={"insight": {"failed": 0}, "stale": False, "count": 1, "history": []}
        ), patch.dict(os.environ, {"ORBIT_METRICS_TOKEN": ""}):
            client = TestClient(orbit.app)
            self.assertEqual(client.get("/metrics").status_code, 404)
            os.environ["ORBIT_METRICS_TOKEN"] = "test-only-token"
            self.assertEqual(client.get("/metrics").status_code, 404)
            self.assertEqual(client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code, 404)
            headers = {"Authorization": "Bearer test-only-token"}
            response = client.get("/metrics", headers=headers)
            self.assertEqual(response.status_code, 200)
            self.assertIn("cloud_samples 1", response.text)
            self.assertEqual(client.post("/metrics", headers=headers).status_code, 404)
