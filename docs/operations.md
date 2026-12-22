# Local operations

## Run modes
- `anomlytic init`: create/check the local SQLite schema.
- `anomlytic sample`: store a single local host sample.
- `anomlytic monitor --interval 5`: continuously collect telemetry; Ctrl+C stops it.
- `anomlytic api`: start the optional HTTP API.
- `streamlit run dashboard/app.py`: start the dashboard in another terminal.

## Data and privacy
The default database is `./anomlytic.db`. It contains hostnames, timestamps and utilisation metrics. Keep it local and do not commit it. No outbound request occurs unless a webhook URL is configured.

## Webhook
Set `ANOMLYTIC_WEBHOOK_URL` to an HTTPS endpoint that accepts JSON POST requests. Delivery is best-effort with a short timeout; failures are logged and do not stop monitoring. Do not put webhook secrets in source control.

## Troubleshooting
- CPU readings may be near zero on the first tick; allow subsequent sampling intervals.
- If the dashboard shows no observations, start the monitor and confirm both processes use the same working directory/database path.
- If the API dependency is missing, install `pip install -e ".[api]"`.
