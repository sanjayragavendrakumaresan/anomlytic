# Anomlytic

Anomlytic is a local-first, explainable time-series anomaly monitoring platform. It collects host telemetry, learns rolling baselines, detects unusual values and combinations, persists evidence in SQLite, and exposes a dashboard and HTTP API.

## Features
- Local host telemetry: CPU, memory, disk, and network throughput.
- Rolling median/MAD detection for robust univariate alerts.
- Regularised Mahalanobis distance for unusual multivariate combinations.
- SQLite persistence, FastAPI endpoints, and a Streamlit dashboard.
- Configurable manual data retention cleanup with a dry-run preview.
- Optional webhook notifications; no telemetry is sent unless configured.
- Synthetic labelled demo data and automated tests.

## Windows quick start
    py -3 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e ".[api,dashboard,dev]"
    anomlytic init

Start collection in terminal 1:
    anomlytic monitor --interval 5

Start the dashboard in terminal 2:
    streamlit run dashboard/app.py

Start the API in terminal 3:
    anomlytic api

Dashboard: http://localhost:8501
API docs: http://127.0.0.1:8000/docs

One-shot sample: `anomlytic sample`. Stop continuous monitoring with Ctrl+C.

## Data retention

Preview records older than 30 days before deleting them:

    anomlytic cleanup --days 30 --dry-run

Delete those records:

    anomlytic cleanup --days 30

The cleanup command affects historical samples and anomaly events only. It does not run automatically, and the dry-run preview leaves the database unchanged.

## Configuration
Copy .env.example to .env. Important settings include ANOMLYTIC_DB_PATH, ANOMLYTIC_INTERVAL_SECONDS, ANOMLYTIC_WARMUP_SAMPLES, ANOMLYTIC_ROLLING_WINDOW, ANOMLYTIC_Z_THRESHOLD and ANOMLYTIC_WEBHOOK_URL.

The API binds to 127.0.0.1 by default. Do not expose it to an untrusted network without authentication and TLS. The first release monitors the local host; remote agents are future work.

## Detection and interpretation
The robust detector uses median absolute deviation (MAD), which is less sensitive to extreme observations than mean/std baselines. The multivariate detector identifies unusual combinations through a regularised covariance model. Evidence helps investigation but is not proof of root cause. Thresholds need environment-specific calibration.

## Development
    pip install -e ".[dev]"
    pytest
    ruff check .

See docs/ for architecture, detection notes, and operations. MIT licensed.
