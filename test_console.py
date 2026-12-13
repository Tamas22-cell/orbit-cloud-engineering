import unittest

from insights import operations


def row(ts, code=200):
    return {"ts": ts, "code": code, "ms": ts, "cpu": 3, "ram": 40}


class Console(unittest.TestCase):
    def test_gap_is_not_recovery(self):
        result = operations([row(1, 500), row(62)], 63)
        self.assertEqual(result["gaps"], 1)
        self.assertEqual(result["events"][1]["state"], "Unknown")

    def test_recovery(self):
        result = operations([row(1, 500), row(16, 0), row(31)], 32)
        self.assertEqual(result["incidents"], 1)
        self.assertEqual(result["events"][0]["checks"], 2)
        self.assertEqual(result["events"][0]["state"], "Recovered")

    def test_stale(self):
        self.assertEqual(operations([row(5)], 60)["events"][0]["state"], "Stale")

    def test_bucket(self):
        series = operations([row(0), row(885, 500), row(891), row(900)], 900)["series"]
        self.assertIsNone(series["900"][0])
        self.assertEqual(series["900"][-2]["errors"], 1)
        self.assertEqual(series["900"][-1]["ms"], 900)
        self.assertEqual(series["3600"][-1]["count"], 3)

    def test_empty(self):
        self.assertEqual(operations([], 10)["series"]["86400"], [None] * 60)
