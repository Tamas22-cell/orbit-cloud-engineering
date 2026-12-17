import unittest
from insights import incident_agent


def samples(count, **overrides):
    return [dict(ts=i*15, code=200, ms=5, cpu=2, ram=50) | overrides
            for i in range(count)]


class IncidentAgentTests(unittest.TestCase):
    def test_normal(self):
        result = incident_agent(samples(3), 30)
        self.assertEqual(result["status"], "normal")
        self.assertFalse(result["automatic_actions"])

    def test_pending(self):
        result = incident_agent(samples(2, ms=400), 15)
        self.assertEqual(result["status"], "watch")
        self.assertEqual(result["findings"][0]["id"], "high_latency")

    def test_critical_priority(self):
        result = incident_agent(samples(21, code=500, cpu=90), 300)
        self.assertEqual(result["status"], "incident")
        self.assertEqual(result["findings"][0]["id"], "probe_failure")
        self.assertTrue(result["findings"][0]["verification"])

    def test_stale(self):
        self.assertEqual(incident_agent([], 100)["findings"][0]["id"], "stale_telemetry")

    def test_recovery(self):
        rows = samples(21, cpu=90)
        rows[-1]["cpu"] = 2
        self.assertEqual(incident_agent(rows, 300)["status"], "normal")
