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


def analyze(report, incidents):
    """Evidence-based hypotheses, never confirmed root causes."""
    actions = {
        "api": "Check Battery Render deployment, health endpoint and service logs.",
        "ethereum": "Check RPC availability, Sepolia connectivity and rate limits.",
        "postgresql": "Check Neon connectivity, compute wake-up and query latency.",
        "ipfs_lookup": "Check blockchain battery record lookup and metadata URI.",
        "ipfs_metadata": "Check Battery metadata endpoint and Pinata gateway.",
        "ipfs": "Check metadata URI, Pinata gateway availability and response time.",
        "predictive_maintenance": "Check screening endpoint and expected synthetic risk score.",
        "digital_twin": "Check simulation endpoint and deterministic energy/thermal model output.",
        "listener": "Check checkpoint age, confirmed block lag and listener logs.",
    }
    components = {c["component"]: c for c in report["components"]}
    api_failed = any(i["component"] == "api" and i["severity"] == "critical" for i in incidents)
    result = []
    for incident in incidents:
        name = incident["component"]
        c = components[name]
        history = c.get("history", [])[-5:]
        failures = sum(row["state"] != "healthy" for row in history)
        hypothesis = "Cause undetermined; inspect component telemetry."
        if api_failed and name != "api":
            hypothesis = "Possible shared Battery API dependency failure; not independently confirmed."
        elif failures >= 3:
            hypothesis = "Repeated failed observations suggest a persistent or recurring issue."
        elif incident["severity"] == "warning":
            hypothesis = "Slow response or missing recent telemetry; cause unconfirmed."
        result.append({"component": name, "hypothesis": hypothesis,
                       "evidence": f"{failures}/{len(history)} recent observations failed",
                       "next_action": actions.get(name, "Inspect component logs.")})
    return result


def alerts(report, incidents):
    """Read-only dashboard alerts; no external delivery or remediation."""
    components = {c["component"]: c for c in report["components"]}
    result = []
    for incident in incidents:
        c = components[incident["component"]]
        history = c.get("history", [])
        streak = 0
        for row in reversed(history):
            if row["state"] == "healthy":
                break
            streak += 1
        if incident["severity"] == "critical" or streak >= 2 or c["stale"]:
            result.append({"component": incident["component"],
                           "severity": incident["severity"],
                           "reason": incident["reason"],
                           "consecutive_failures": streak})
    return result
