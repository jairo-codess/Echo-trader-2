# ECHO scan-only worker deployment

This worker performs market-data scans and opportunity ranking only. It does
not approve trades, submit orders, or enable live trading.

## Required environment variables

- `ECHO_AUTO_SCAN_ENABLED=true` — explicit opt-in to start the worker.
- `ECHO_SCAN_INTERVAL_SECONDS=60` — one-minute interval (the code enforces
  a minimum of 60 seconds).
- `ALPACA_API_KEY` — Alpaca paper-account API key.
- `ALPACA_SECRET_KEY` — matching Alpaca paper-account secret.
- `ECHO_MODE=paper` — keep the application in paper mode.
- `DATABASE_PATH=/app/data/echo.db` — path on a persistent mounted volume.

Store credentials in the hosting provider's secret/environment-variable
manager. Never commit keys or paste them into source files.

## Container

Build using the repository root as the Docker build context:

```sh
docker build -f Dockerfile.worker -t echo-scan-worker .
```

Run with a persistent volume mounted at `/app/data` and the environment
variables above. The container intentionally defaults
`ECHO_AUTO_SCAN_ENABLED` to false, so it will exit with a clear error until
the operator explicitly enables scan-only automation.

## Important deployment boundary

The Streamlit dashboard and this worker are separate processes. A database
file on the worker's disk is not automatically shared with Streamlit Cloud.
Use a deliberately shared persistent database/storage service or an
appropriately shared volume before expecting worker scan history to appear
in the dashboard. Do not point two unrelated hosts at a local SQLite path.

This worker does not place paper orders. Automatic paper execution is a
separate future project and must not be enabled by deploying this container.

## Operational checks before enabling

1. Confirm the host supports a persistent, always-on worker process.
2. Confirm the host's storage is persistent and backups are configured.
3. Add Alpaca paper credentials as host secrets.
4. Confirm the configured account is paper-only.
5. Start with `ECHO_AUTO_SCAN_ENABLED=false`; inspect logs and environment.
6. Enable scan-only mode explicitly and confirm scans happen only during
   Alpaca-reported regular market hours.
7. Monitor provider rate limits, worker restarts, and database growth.
