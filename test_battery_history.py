import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from battery_history import History

class HistoryTests(unittest.TestCase):
    def test_empty_and_collected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "battery.db"
            history = History(path)
            self.assertTrue(all(c["stale"] for c in history.report()["components"]))
            row = {"component":"api","state":"healthy","http_status":200,
                   "latency_ms":42,"checked_at":time.time()}
            with patch("battery_history.snapshot", return_value={"checks":[row]}):
                history.collect()
            api = History(path).report()["components"][0]
            self.assertEqual(api["samples"], 1)
            self.assertEqual(api["success_percent"], 100)
            self.assertFalse(api["stale"])
            self.assertFalse((Path(folder) / "probes.db").exists())

    def test_old_samples(self):
        with tempfile.TemporaryDirectory() as folder:
            history = History(Path(folder) / "battery.db")
            row = {"component":"api","state":"unreachable","http_status":None,
                   "latency_ms":5000,"checked_at":time.time()-90000}
            with patch("battery_history.snapshot", return_value={"checks":[row]}):
                history.collect()
            self.assertEqual(history.report()["components"][0]["samples"], 0)

if __name__ == "__main__":
    unittest.main()
