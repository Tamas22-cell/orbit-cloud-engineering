[![ORBIT Cloud Engineering – Open the live dashboard](./assets/orbit-cloud-engineering.jpg)](https://orbit-cloud-engineering.onrender.com/)

# Orbit | Cloud Engineering

[Open the live Orbit dashboard](https://orbit-cloud-engineering.onrender.com/) · [CI checks](https://github.com/Tamas22-cell/orbit-cloud-engineering/actions)

The hosted demonstration measures its own API and retains a rolling 24-hour history on the configured persistent Render disk. The local and Kubernetes examples have separate storage behavior. The deployed branch is `feat/battery-monitoring-isolated`.

Independent local observability lab. No existing application, cloud account, service credentials or external monitoring target is required. Orbit only probes its own loopback health endpoint. Use a private development machine. Keep the default local mode private. For a hosted demonstration use the restricted public mode described below.

## Explore the console

| Workspace | What to inspect |
| --- | --- |
| [Overview](https://orbit-cloud-engineering.onrender.com/#overview) | Select latency, CPU or memory across 15 minutes, one hour or 24 hours. Inspect any interval and review recent GitHub Actions runs. |
| [Reliability](https://orbit-cloud-engineering.onrender.com/#reliability) | Review incidents, sample gaps and error budget. Filter checks, export CSV or simulate failures. |
| [Infrastructure](https://orbit-cloud-engineering.onrender.com/#infrastructure) | Explore the service map, local configuration checks and Kubernetes scaling policy. |
| [FinOps](https://orbit-cloud-engineering.onrender.com/#finops) | Compare your own AWS, Azure and Google Cloud quotes in EUR. Test potential savings from eliminating idle hours. |

[Architecture, metric definitions and recovery guidance](./ARCHITECTURE.md)

## Start on Windows

Extract the entire ZIP into a new folder. Install Python 3.12 with the Windows Python launcher. Double-click **Start.cmd**. It creates a private virtual environment, installs dependencies and starts the dashboard at http://127.0.0.1:8787. The first install requires internet access. Leave the console open. Stop with Ctrl+C. Port 8787 must be free.

For manual setup on Linux or macOS with Python 3.12:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

## Read the dashboard

- The FastAPI process checks /health every 15 seconds after the previous check completes. The dashboard refreshes independently. Use Refresh after startup.
- Successful probes = HTTP 200 checks with the expected body divided by recorded checks in the last 24 hours. An absent sample is not counted. A stopped process cannot record its own downtime. P95 uses nearest rank on successful probes. The chart includes failures, in probe order. Code 0 indicates a connection failure or timeout.
- CPU is process usage relative to one core. RSS measures process memory in MiB. Data older than 45 seconds is stale. Use one worker per database.
- FinOps calculates hourly price × hours × instances + other costs. Use Save on this device to restore the current plan after reload. Export/import JSON to transfer plans between devices. Private browsing and clearing site data can remove saved plans. No provider billing API is connected.
- /ready reports probe freshness and collector health. /metrics exports Prometheus gauges. /api/status includes the last 120 probes and rolling statistics. /docs lists routes.

## Optional monitoring stack

Stop the Python instance first. Docker Compose uses its own named volumes. From PowerShell with Docker Desktop running:

```powershell
$env:GRAFANA_PASSWORD = Read-Host "Choose a unique local Grafana password"
docker compose up --build -d
docker compose ps
```

Open Grafana at http://127.0.0.1:3000 with admin and the chosen password. Select **Orbit | Cloud Engineering**. Prometheus at http://127.0.0.1:9090 scrapes the app from a separate container. The OrbitUnreachable rule fires after one minute of failed checks or stale data. Inspect /alerts on Prometheus. No notifications are sent. The stack cannot detect its entire host going offline. Use docker compose down to stop it while preserving volumes. Keep the password for the existing Grafana volume.

## Automated security maintenance

The Security checks workflow audits both runtime and optional tracing dependencies with pip-audit and scans application Python files with Bandit. It runs on pushes and pull requests to main, every Monday, and on manual request. Dependabot checks Python packages and GitHub Actions weekly and opens grouped update pull requests. Review dependency updates and workflow results before merging. Security scans do not replace production monitoring or a manual review.

## Recovery drill

For native execution use the virtual environment Python. On Windows replace python below with .venv\Scripts\python.exe. Back up while the server runs. Use a new filename every time.

```powershell
python recovery.py backup backups/checkpoint.db
```

Stop the server, then restore to a fresh path. This preserves the original. The utility checks SQLite integrity and refuses existing destinations.

```powershell
$env:CLOUD_DB = "data/recovered.db"
python recovery.py restore backups/checkpoint.db
python app.py
```

Check the probe log. Samples older than 24 hours expire normally. Stop and use Remove-Item Env:CLOUD_DB to switch back. For Compose, run docker compose exec orbit python recovery.py backup /data/checkpoint.db and docker compose cp orbit:/data/checkpoint.db ./checkpoint.db to copy the snapshot out. This covers probe history only. Keep backups private.

## Verification and release

Run python -m unittest -v in the project directory. With Orbit running locally, python load_test.py issues 40 loopback checks with four workers and reports p95. Run only when Orbit owns port 8787. For manifest validation install pyyaml and kubernetes-validate==1.37.0 then run python check_infra.py.

The included GitHub Actions workflow runs in a new repository after upload. It checks Python, manifests, Terraform, Docker Compose, Prometheus and Grafana. Version tags beginning with v package the built image as a workflow artifact. The hosted Render service automatically deploys the configured deployment branch after merges. CI success and deployment status are separate checks.

## Optional Kubernetes lab

infra/main.tf manages an isolated orbit-lab namespace, a Deployment, an internal Service and a CPU-based HPA (65% of requested CPU, one to four replicas). The YAML files are Terraform templates. Use a disposable Kubernetes cluster with Metrics Server, an explicit kubeconfig context and an accessible container image pinned to a SHA-256 digest. Cluster resources may incur costs.

```sh
cd infra
terraform init
terraform validate
terraform plan -var='context=YOUR_TEST_CONTEXT' -var='image=YOUR_REGISTRY/orbit@sha256:YOUR_DIGEST'
```

Review the plan before any deployment. Each replica has a separate ephemeral SQLite database. History disappears when its pod is removed. Client IP affinity helps keep one dashboard session on one replica but does not aggregate history. The Compose monitoring stack is separate from the Kubernetes example.

## Operations console

The reliability panel tracks an internal 99.5% probe objective over a rolling 24-hour window. Remaining failures = floor(recorded checks / 200) minus failures. Below 200 checks even a single failure exhausts the budget. Coverage compares observations with 5,760 nominal daily intervals. Neither percentage measures contractual uptime.

After 20 successful prior probes, the latest successful observation is compared with up to 60 previous checks. The threshold is the median plus the greater of six scaled median absolute deviations and an absolute floor (25 ms, 20 CPU percentage points, 32 MiB RSS). Each signal is a troubleshooting suggestion. The four simulator buttons run synthetic examples without modifying history.

Search by local time or status and export up to 120 matching observations as CSV with UTC timestamps. Use Print / save PDF to capture the dashboard. FinOps uses your own estimate of avoidable idle hours per instance. Fixed costs remain unchanged.

Configuration checks inspect seven properties in the bundled Compose and Kubernetes files. They describe intended settings only. No cluster credentials or cloud provider access are needed.

### Optional local incident assistant

For native execution with a local Ollama model already installed, set the following PowerShell variable before starting the process:

```powershell
$env:ORBIT_OLLAMA_MODEL = "qwen2.5:7b"
.\Start.cmd
```

When alerts are active, click Explain with local Ollama. Only rule-generated English observations go to the local Ollama endpoint. Review its output independently. It cannot execute actions. Model availability and quality depend on your machine.

### Optional OpenTelemetry

Install the tracing extras into the native environment. The first command below assumes Start.cmd has created the environment. The second runs a temporary local receiver and verifies a test span. Set the endpoint only when you have a trusted OTLP/HTTP collector running.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-tracing.txt
.venv\Scripts\python.exe check_tracing.py
$env:OTEL_EXPORTER_OTLP_TRACES_ENDPOINT = "http://127.0.0.1:4318/v1/traces"
.venv\Scripts\python.exe app.py
```

Orbit exports route-level spans with response status. No request bodies or query strings are added. The SDK may attach environment metadata. The default container image omits tracing extras.

## Public cloud demo

Deploy the root Dockerfile as a single instance with ORBIT_PUBLIC=1, PORT=8787 and the health check path /health. Render also enables public mode automatically. The image listens on port 8787. The public demo displays only this instance's synthetic health probes, process CPU/RSS and the bundled configuration checks. It has no connection to other services or customer data. Interactive API docs, write operations and Ollama are disabled. Prometheus metrics require an explicitly configured bearer token in public mode. The status response is cached for up to three seconds. SQLite persistence depends on the configured volume. The hosted instance uses a persistent disk; Kubernetes example pods use ephemeral storage. Gaps do not count as successful probes. Check the deployment with python check_public.py followed by the HTTPS URL.


## Hosted operations capabilities

- Sustained alerts distinguish pending and firing conditions, with recovery after the condition clears.
- The Incident Agent is deterministic, read-only triage with evidence, hypotheses and suggested verification; it is not an LLM or an autonomous remediation agent.
- Collector self-healing restarts a failed collection coroutine with exponential backoff capped at 60 seconds. It never restarts the server or changes storage.
- FinOps reports successful-sample process CPU and RSS percentiles, peak RSS and nominal coverage. These are not container-wide metrics or provider billing data.
- The multi-cloud planner describes EKS, AKS and GKE deployment considerations; no live provider integration or provisioning is performed.
- GitHub CI runs a disposable kind cluster, validates Terraform, tests workload readiness and pod replacement. Actual HPA scaling under load and Terraform apply are not validated by that workflow.
- Telemetry outages return sanitized HTTP 503 responses with Retry-After on status and metrics routes. Liveness remains independent of database readiness.

See [operations architecture](./ARCHITECTURE.md) for deployment boundaries and remaining verification.
