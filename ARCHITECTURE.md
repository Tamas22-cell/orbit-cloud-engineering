# Orbit architecture and operating notes

## Request and measurement paths

```mermaid
flowchart TD
  Browser -->|GET dashboard and status| API[FastAPI]
  Browser -->|Public workflow runs| GitHub[GitHub Actions API]
  Collector -->|Loopback health probe| API
  Collector -->|Write observation| DB[(SQLite)]
  API -->|Read rolling window| DB
  API -. Local mode only .-> Ollama
  Prometheus -. Local or authenticated HTTPS scrape .-> API
  Grafana -. Local queries .-> Prometheus
```

Orbit runs one process and one collector per database. The health path checks application responsiveness. Readiness also requires a running collector and a fresh observation. The browser refreshes status every 15 seconds while visible. Public status responses share a three-second in-process cache. The application never sends cloud pricing inputs to a server.

## Interpreting signals

| Indicator | Interpretation |
| --- | --- |
| Success | Successful recorded probes divided by all recorded probes over 24 hours |
| P95 | Nearest-rank duration across successful checks only |
| Performance | Peak by metric in each of 60 equal intervals, including failed attempts |
| Red interval | One or more probes failed in the interval |
| Empty interval | No observations. Lines stop at gaps |
| Incident | Consecutive failed attempts until the next passing observation |
| Unknown | Sampling stopped for over 45 seconds before recovery could be confirmed |
| Coverage | Samples divided by 5,760 nominal daily checks, capped at 100% |

Intervals are 15 seconds, one minute or 24 minutes. The timeline groups observations within the retained window. Gaps before the first retained sample cannot be inferred. Incident times are observation times, not exact outage boundaries. An internal probe cannot measure internet reachability or provider uptime.

## Deployment and failure handling

1. Check /health and /ready after rollout. A fresh process may need a few seconds to collect its first sample.
2. If checks are stale, inspect the collector process and database write permissions. A sleep or restart can remove ephemeral history. Keep one worker per SQLite file.
3. For a failing check, filter the probe log by HTTP code or error, then export CSV. Review process metrics for the same interval. Never treat a simulated result as a live incident.
4. The delivery card queries the public GitHub API from the browser on load and every five minutes while visible. API throttling or network failure leaves a link to Actions. CI status and the deployed revision are independent.
5. The public demo exposes read-only health and console routes. The optional local stack enables Prometheus and Grafana. No Kubernetes cluster or cloud billing account is consulted.
6. Revert a faulty release using a reviewed Git revert on the configured Render deployment branch. Verify the resulting deployment and check the new revision in Render. For native SQLite restore, follow the README recovery drill.

## Verification

Run the unit suite first. For the browser suite install Playwright and its Chromium shell, launch a separate Orbit process with ORBIT_PUBLIC=1, and run python check_browser.py. The browser test supplies a controlled GitHub response so network outages do not break CI. It checks desktop and mobile layouts, navigation, input validation, theme persistence, incident simulation, chart inspection and CSV/PDF export. The live dashboard never uses these fixture values.


## Hosted deployment and verification boundaries

Render deploys `feat/battery-monitoring-isolated` with Dockerfile.battery, mounting the existing Orbit app. The hosted SQLite file resides on the persistent disk; local and Kubernetes configurations are independent. Retention is 24 hours, not an archival backup. Do not expose bearer credentials in logs or source control.

| Capability | Verification |
| --- | --- |
| Sustained alerts and incident triage | Unit tests and console checks |
| FinOps utilization | Unit tests; process-level telemetry, no billing API |
| Kubernetes | Disposable kind runtime, readiness and pod replacement |
| Terraform | Configuration validation, no live apply |
| Collector recovery | Fault-injection unit tests for retry and cancellation |
| Production hardening | Unit tests for sanitized outage responses |
| Multi-cloud | Planning guidance only |
| External monitoring | Authenticated scrape configuration; continuous live scrape and external notifications still require setup |

The optional `compose.cloud-monitoring.yaml` stack can run on a trusted machine with Docker. Provide ORBIT_METRICS_TOKEN and GRAFANA_PASSWORD securely in the environment. Start with `docker compose -f compose.cloud-monitoring.yaml up -d`; keep the machine running for continuous external collection. Access Prometheus and Grafana through localhost. No new cloud service is provisioned.

Before claiming production readiness, verify live endpoint behavior, external alert delivery, backup restoration on a separate target, workload capacity, and operational ownership. A successful CI run is not proof of those items.
