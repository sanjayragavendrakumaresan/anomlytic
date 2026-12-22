# Local operations

## Run modes
- `anomlytic init`: create/check the local SQLite schema.
- `anomlytic sample`: store a single local host sample.
- `anomlytic monitor --interval 5`: continuously collect telemetry; Ctrl+C stops it.
- `anomlytic cleanup --days 30 --dry-run`: preview how many samples and anomalies are older than 30 days.
- `anomlytic cleanup --days 30`: permanently delete samples and anomalies older than 30 days.
- `anomlytic api`: start the optional local HTTP API.
- `streamlit run dashboard/app.py`: start the dashboard in another terminal.

Cleanup defaults to a 30-day retention period. Run it manually when you want to reclaim database space; monitoring does not delete history automatically. The dry-run option is recommended before permanent deletion.

## Data and privacy
The default database is `./anomlytic.db`. It contains hostnames, timestamps and utilisation metrics. Keep it local and do not commit it. No outbound request occurs unless a webhook URL is configured.

## Webhook
Set `ANOMLYTIC_WEBHOOK_URL` to an HTTPS endpoint that accepts JSON POST requests. Delivery is best-effort with a short timeout; failures are logged and do not stop monitoring. Do not put webhook secrets in source control.

## Troubleshooting
- CPU readings may be near zero on the first tick; allow subsequent sampling intervals.
- If the dashboard shows no observations, start the monitor and confirm both processes use the same working directory/database path.
- If the API dependency is missing, install `pip install -e ".[api]"`.
