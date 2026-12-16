# Battery infrastructure monitoring

This experimental module is separate from the existing Orbit application. No existing routes, assets, Dockerfile, database or Battery Passport code are changed.

## Local verification

From the repository root with existing dependencies installed:

    python -m unittest -v test_battery_monitor test_battery_history
    python battery_monitor.py
    python -m uvicorn battery_console:app --host 127.0.0.1 --port 8788

Open http://127.0.0.1:8788. The console makes fixed HTTPS GET checks every five minutes. It stores only status, timing and component names in its own SQLite file. Set BATTERY_MONITOR_DB to a dedicated path if needed. The live probe command contacts the public Battery API; unit tests mock network calls.

## Deployment gate

Do not replace the existing Orbit startup command with this standalone console. The current Dockerfile does not package these new files. A future opt-in integration must preserve existing routes and public security policy. No new cloud service is required for local testing. Durable storage requires a separately approved persistent volume or dedicated database credentials; never reuse production Battery Passport write credentials. Observed success is not contractual uptime. Missing observations are not successes. No IPFS or event listener health is inferred from these checks.

## Diagnostics

Unreachable means a transport failure or timeout. HTTP error means an unsuccessful HTTP response. Invalid response means a malformed or oversized response. Degraded means the expected health contract was not satisfied. Stale means no recent sample. These are observations, not verified root causes.
