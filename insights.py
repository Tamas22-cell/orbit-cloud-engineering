"""Deterministic diagnosis. Scenarios use private copies of samples."""

from statistics import median

TARGET = 99.5
MIN_SAMPLES = 20


def diagnose(rows, stale=False):
    alerts = []
    failures = sum(row["code"] != 200 for row in rows)
    # One failed probe per 200 observations is within this lab's objective.
    budget = len(rows) // 200 - failures
    if stale:
        alerts.append("Telemetry is missing or stale. Check the collector first.")
    if rows and rows[-1]["code"] != 200:
        alerts.append("Health check failed. Check the API process and local port 8787.")
    baseline = [r for r in rows[:-1][-60:] if r["code"] == 200]
    if len(baseline) >= MIN_SAMPLES and rows[-1]["code"] == 200:
        for field, floor, advice in [
            ("ms", 25, "Latency spike. Compare request traces and CPU usage."),
            ("cpu", 20, "CPU spike. Inspect active workloads before scaling."),
            ("ram", 32, "Memory spike. Inspect RSS trends and retained objects."),
        ]:
            center = median(r[field] for r in baseline)
            mad = median(abs(r[field] - center) for r in baseline)
            if rows[-1][field] > center + max(floor, 6 * 1.4826 * mad):
                alerts.append(advice)
    if budget < 0:
        alerts.append("Probe error budget exceeded. Review failed checks in the log.")
    return {
        "objective": TARGET,
        "remaining": budget if rows else None,
        "failed": failures,
        "alerts": alerts,
        "baseline": len(baseline),
        "coverage": round(100 * min(1, len(rows) / 5760), 2),
    }


def simulate(scenario):
    rows = [{"code": 200, "ms": 5, "cpu": 2, "ram": 50} for _ in range(25)]
    rows[-1].update(
        {
            "timeout": {"code": 0, "ms": 3000},
            "latency": {"ms": 450},
            "cpu": {"cpu": 95},
            "memory": {"ram": 220},
        }[scenario]
    )
    return diagnose(rows)


def operations(rows, now):
    """Treat missing telemetry independently from consecutive failed probes."""
    events = []
    previous = None
    active = None
    for r in rows:
        if previous is not None and r["ts"] - previous > 45:
            if active:
                active["state"] = "Unknown"
                active = None
            events.append(
                {
                    "kind": "Gap",
                    "start": previous,
                    "end": r["ts"],
                    "state": "No samples",
                }
            )
        if r["code"] != 200:
            if not active:
                active = {
                    "kind": "Failure",
                    "start": r["ts"],
                    "state": "Open",
                    "checks": 0,
                    "code": r["code"],
                }
                events.append(active)
            active["checks"] += 1
        elif active:
            active.update(state="Recovered", end=r["ts"])
            active = None
        previous = r["ts"]
    if previous is not None and now - previous > 45:
        if active:
            active["state"] = "Unknown"
        events.append({"kind": "Gap", "start": previous, "end": now, "state": "Stale"})
    return {
        "incidents": sum(e["kind"] == "Failure" for e in events),
        "gaps": sum(e["kind"] == "Gap" for e in events),
        "events": events[-40:][::-1],
        "series": {
            str(seconds): aggregate(rows, now, seconds)
            for seconds in (900, 3600, 86400)
        },
    }


def aggregate(rows, now, seconds):
    """Keep 60 equal time buckets. Empty intervals stay empty."""
    groups = [[] for _ in range(60)]
    for row in rows:
        age = now - row["ts"]
        if 0 <= age < seconds:
            groups[59 - int(age * 60 / seconds)].append(row)
    result = []
    for group in groups:
        if not group:
            result.append(None)
            continue
        result.append(
            {
                "ms": max(r["ms"] for r in group),
                "cpu": max(r["cpu"] for r in group),
                "ram": max(r["ram"] for r in group),
                "count": len(group),
                "errors": sum(r["code"] != 200 for r in group),
            }
        )
    return result


def sustained_alerts(rows, now):
    """Evaluate contiguous observations; gaps never count as sustained faults."""
    rules = [
        ("probe_failure", "critical", 60, lambda r: r["code"] != 200),
        ("high_latency", "warning", 120, lambda r: r["code"] == 200 and r["ms"] > 250),
        ("high_cpu", "warning", 300, lambda r: r["cpu"] > 85),
        ("high_memory", "warning", 300, lambda r: r["ram"] > 400),
    ]
    if not rows or now - rows[-1]["ts"] > 45:
        return [{"id": "stale_telemetry", "severity": "critical", "state": "firing",
                 "since": rows[-1]["ts"] + 45 if rows else None}]
    result = []
    for key, severity, duration, matches in rules:
        if not matches(rows[-1]):
            continue
        start = previous = rows[-1]["ts"]
        for row in reversed(rows[:-1]):
            if previous - row["ts"] > 45 or not matches(row):
                break
            start = previous = row["ts"]
        elapsed = rows[-1]["ts"] - start
        result.append({"id": key, "severity": severity, "since": start,
                       "duration_seconds": round(elapsed, 1),
                       "state": "firing" if elapsed >= duration else "pending"})
    return result


def incident_agent(rows, now, alerts=None):
    """Read-only evidence-based triage. Hypotheses are not verified root causes."""
    alerts = sustained_alerts(rows, now) if alerts is None else alerts
    runbooks = {
        "stale_telemetry": ("Telemetry unavailable", "Check collector and deployment logs", "Confirm fresh samples resume"),
        "probe_failure": ("Service health failure", "Inspect health response and application logs", "Confirm successful health probes"),
        "high_latency": ("Sustained probe latency", "Inspect traces and resource saturation", "Confirm latency returns below threshold"),
        "high_cpu": ("CPU saturation", "Inspect active workloads and concurrency", "Confirm CPU returns below threshold"),
        "high_memory": ("Memory pressure", "Inspect RSS trend and memory limits", "Confirm RSS stabilizes below threshold"),
    }
    findings = []
    for alert in alerts:
        title, action, verify = runbooks[alert["id"]]
        findings.append({"id": alert["id"], "hypothesis": title,
                         "severity": alert["severity"], "state": alert["state"],
                         "evidence": {"since": alert["since"],
                                      "duration_seconds": alert.get("duration_seconds")},
                         "next_action": action, "verification": verify})
    findings.sort(key=lambda f: (f["state"] != "firing", f["severity"] != "critical", f["id"]))
    return {"mode": "rule_based_read_only", "findings": findings,
            "status": "incident" if any(f["state"] == "firing" for f in findings)
                      else "watch" if findings else "normal",
            "automatic_actions": False}


def utilization_review(rows, now):
    """Descriptive process metrics; not a billing or container sizing recommendation."""
    recent = [r for r in rows if 0 <= now-r["ts"] <= 86400 and r["code"] == 200]
    coverage = min(1, len(recent)/5760)
    if len(recent) < 240 or not rows or now-rows[-1]["ts"] > 45:
        return {"status": "insufficient_data", "samples": len(recent), "coverage": round(coverage*100, 2)}
    def percentile(field):
        values = sorted(r[field] for r in recent)
        return round(values[(95*len(values)+99)//100-1], 2)
    cpu = percentile("cpu")
    ram = percentile("ram")
    peak_ram = round(max(r["ram"] for r in recent), 2)
    guidance = "Review resource pressure and platform metrics." if cpu > 85 or ram > 400 else (
        "Review capacity only after a representative workload and container-level metrics." if coverage >= 0.9 else
        "Collect a full representative day before reviewing capacity.")
    return {"status": "observed", "samples": len(recent), "coverage": round(coverage*100, 2),
            "cpu_p95": cpu, "rss_p95_mib": ram, "rss_peak_mib": peak_ram,
            "guidance": guidance, "automatic_resize": False}
