import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import orbit_battery

class IntegrationTests(unittest.TestCase):
    def test_original_health(self):
        client = TestClient(orbit_battery.app)
        self.assertEqual(client.get("/health").text, "ok")

    def test_disabled(self):
        with patch.object(orbit_battery, "enabled", False):
            client = TestClient(orbit_battery.app)
            self.assertEqual(client.get("/battery/").status_code, 404)

    def test_reject_write(self):
        with patch.object(orbit_battery, "enabled", True):
            client = TestClient(orbit_battery.app)
            self.assertEqual(client.post("/battery/api/battery").status_code, 404)

if __name__ == "__main__":
    unittest.main()
