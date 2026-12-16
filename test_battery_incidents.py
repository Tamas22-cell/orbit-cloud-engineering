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


class IncidentAnalysisTests(unittest.TestCase):
    def test_dependency_hypothesis(self):
        from battery_incidents import analyze
        report = {"components": [{"component": "api", "history": []},
                                  {"component": "ipfs", "history": [{"state": "unreachable"}]}]}
        incidents = [{"component": "api", "severity": "critical"},
                     {"component": "ipfs", "severity": "high"}]
        result = analyze(report, incidents)
        self.assertIn("Possible shared", result[1]["hypothesis"])
        self.assertIn("1/1", result[1]["evidence"])
        self.assertEqual(analyze(report, []), [])


class AlertTests(unittest.TestCase):
    def test_repeated_failure(self):
        from battery_incidents import alerts
        component = {"component": "ipfs", "stale": False, "history": [{"state": "unreachable"}]}
        incidents = [{"component": "ipfs", "severity": "high", "reason": "Timeout"}]
        report = {"components": [component]}
        self.assertEqual(alerts(report, incidents), [])
        component["history"].append({"state": "unreachable"})
        self.assertEqual(alerts(report, incidents)[0]["consecutive_failures"], 2)
