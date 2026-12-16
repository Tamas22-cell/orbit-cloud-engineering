"""Deterministic incident classification; observations are not root causes."""
def diagnose(report):
    incidents = []
    for component in report["components"]:
        name = component["component"]
        latest = component["latest"]
        if component["stale"] or latest is None:
            severity, reason = "warning", "No recent observation"
        elif latest["state"] != "healthy":
            severity = "critical" if name == "api" else "high"
            reason = {"unreachable":"Transport failure or timeout",
                      "http_error":"Unsuccessful HTTP response",
                      "invalid_response":"Invalid response",
                      "degraded":"Health contract not satisfied"}.get(latest["state"], "Unexpected probe state")
        elif latest["latency_ms"] >= 2000:
            severity, reason = "warning", "Response latency at least 2000 ms"
        else:
            continue
        incidents.append({"component":name,"severity":severity,"reason":reason,
                          "observed_at":latest["checked_at"] if latest else None})
    order = {"critical":0,"high":1,"warning":2}
    return sorted(incidents, key=lambda item: order[item["severity"]])
