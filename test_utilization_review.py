import unittest
from insights import utilization_review

def samples(n, cpu=2, ram=50):
    return [dict(ts=i*15, code=200, ms=5, cpu=cpu, ram=ram) for i in range(n)]

class UtilizationTests(unittest.TestCase):
    def test_insufficient(self):
        self.assertEqual(utilization_review(samples(10), 135)["status"], "insufficient_data")

    def test_observed(self):
        result = utilization_review(samples(240), 3585)
        self.assertEqual(result["cpu_p95"], 2)
        self.assertEqual(result["rss_p95_mib"], 50)
        self.assertFalse(result["automatic_resize"])

    def test_stale(self):
        self.assertEqual(utilization_review(samples(240), 4000)["status"], "insufficient_data")

    def test_pressure(self):
        result = utilization_review(samples(240, cpu=90), 3585)
        self.assertIn("pressure", result["guidance"])
