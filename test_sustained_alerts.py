import unittest
from insights import sustained_alerts


def samples(count, **overrides):
    return [dict(ts=i*15, code=200, ms=5, cpu=2, ram=50) | overrides
            for i in range(count)]


class SustainedAlertsTests(unittest.TestCase):
    def test_pending_and_firing(self):
        self.assertEqual(sustained_alerts(samples(8, ms=300), 105)[0]["state"], "pending")
        self.assertEqual(sustained_alerts(samples(9, ms=300), 120)[0]["state"], "firing")

    def test_gap_resets_duration(self):
        rows = samples(9, ms=300)
        rows[-1]["ts"] += 60
        self.assertEqual(sustained_alerts(rows, 180)[0]["duration_seconds"], 0)

    def test_recovery(self):
        rows = samples(9, ms=300)
        rows[-1]["ms"] = 5
        self.assertEqual(sustained_alerts(rows, 120), [])

    def test_stale(self):
        self.assertEqual(sustained_alerts(samples(1), 46)[0]["id"], "stale_telemetry")

    def test_failure_and_resources(self):
        rows = samples(21, code=500, cpu=90, ram=450)
        self.assertEqual({a["id"] for a in sustained_alerts(rows, 300) if a["state"] == "firing"},
                         {"probe_failure", "high_cpu", "high_memory"})
