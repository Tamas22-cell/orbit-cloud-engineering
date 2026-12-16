import unittest
from battery_incidents import diagnose

class IncidentTests(unittest.TestCase):
    def test_priority(self):
        def component(name, state, stale=False, latency=10):
            return {"component":name,"stale":stale,"latest":{"state":state,"latency_ms":latency,"checked_at":1}}
        report = {"components":[component("postgresql","http_error"),component("api","unreachable"),component("ethereum","healthy",latency=2500)]}
        self.assertEqual([x["severity"] for x in diagnose(report)],["critical","high","warning"])

    def test_missing(self):
        self.assertEqual(diagnose({"components":[{"component":"api","stale":True,"latest":None}]})[0]["severity"],"warning")

    def test_healthy(self):
        self.assertEqual(diagnose({"components":[{"component":"api","stale":False,"latest":{"state":"healthy","latency_ms":10}}]}),[])

if __name__ == "__main__":
    unittest.main()
