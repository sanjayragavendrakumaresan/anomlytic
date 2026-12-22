# Anomlytic

**Anomlytic** is a local-first, explainable time-series anomaly monitoring platform for observing host resource behaviour, learning rolling baselines, identifying unusual measurements and metric combinations, and retaining the evidence needed to investigate them.

It is designed as a continuously running monitoring service rather than a one-off anomaly detection script. A collector gathers machine telemetry, validation checks each observation, online detectors analyse the incoming time series, SQLite stores samples and anomaly events, and optional interfaces expose the collected information through an HTTP API and a live dashboard.

The project currently focuses on monitoring the machine on which Anomlytic is running. Its detection approach combines robust univariate statistics with multivariate distance analysis. It deliberately favours interpretable statistical methods over a black-box prediction pipeline.

> **Project status:** Anomlytic is an actively developed v0.1.0 project. The core local monitoring pipeline, statistical detectors, SQLite persistence, command-line interface, optional API, Streamlit dashboard, webhook delivery, data-retention command, synthetic data generator, documentation and automated tests are present. The roadmap at the end describes work that is not yet implemented.

---

## Contents

- [Why Anomlytic?](#why-anomlytic)
- [Project goals](#project-goals)
- [Current capabilities](#current-capabilities)
- [System architecture](#system-architecture)
- [Monitoring data and metrics](#monitoring-data-and-metrics)
- [Anomaly detection](#anomaly-detection)
  - [Rolling median and MAD detector](#1-rolling-median-and-mad-detector)
  - [Regularised Mahalanobis detector](#2-regularised-mahalanobis-detector)
  - [Warm-up and rolling windows](#warm-up-and-rolling-windows)
  - [Severity and evidence](#severity-and-evidence)
  - [Detection limitations](#detection-limitations)
- [Repository structure](#repository-structure)
- [Requirements](#requirements)
- [Installation](#installation)
  - [Windows](#windows)
  - [Linux and macOS](#linux-and-macos)
- [Configuration](#configuration)
- [Running Anomlytic](#running-anomlytic)
  - [Initialise the database](#1-initialise-the-database)
  - [Collect one sample](#2-collect-one-sample)
  - [Start continuous monitoring](#3-start-continuous-monitoring)
  - [Start the API](#4-start-the-api)
  - [Start the dashboard](#5-start-the-dashboard)
- [Command-line reference](#command-line-reference)
- [HTTP API reference](#http-api-reference)
- [Webhook notifications](#webhook-notifications)
- [SQLite storage and retention](#sqlite-storage-and-retention)
- [Synthetic demo data](#synthetic-demo-data)
- [Testing and code quality](#testing-and-code-quality)
- [How a monitoring cycle works](#how-a-monitoring-cycle-works)
- [Design decisions](#design-decisions)
- [Security, privacy and operational notes](#security-privacy-and-operational-notes)
- [Troubleshooting](#troubleshooting)
- [Current limitations](#current-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

---

## Why Anomlytic?

Resource monitoring tools commonly display current CPU, memory, disk or network utilisation. That is useful, but a number on its own does not always tell an operator whether a machine is behaving unusually.

For example:

- CPU utilisation can be high for a legitimate workload, or unexpectedly high for a normally idle machine.
- Memory usage can rise gradually over time instead of producing one obvious spike.
- CPU, memory and disk measurements can each look individually ordinary while their combined behaviour is unusual.
- A short-lived spike can disappear before somebody checks a dashboard.
- Historical observations are useful only if they can be stored, queried and connected to the alert that they produced.

Anomlytic addresses this problem by building a historical baseline from incoming observations and comparing new measurements with that baseline. It uses two complementary statistical detectors:

1. A rolling median and median absolute deviation (MAD) detector for unusual individual metric values.
2. A regularised Mahalanobis-distance detector for unusual combinations of selected metrics.

When a detector identifies an anomaly, Anomlytic stores an event with its timestamp, host, detector name, score, severity, summary and supporting evidence. This makes it possible to inspect not only that an alert occurred, but also which measurements contributed to it.

## Project goals

The project is built around the following engineering goals.

### 1. Continuous monitoring

Monitoring should run as a process and repeatedly collect observations at a configurable interval. A failed collection cycle should be logged without immediately terminating the entire monitoring loop.

### 2. Explainable detection

An anomaly should include information about the observed values and their reference baseline. The project uses statistical methods whose calculations and assumptions can be inspected.

### 3. Complementary detection methods

A single metric threshold is not enough to represent every kind of unusual behaviour. Anomlytic combines per-metric robust scoring with multivariate analysis.

### 4. Local-first data handling

The collector reads local host information and stores it in a local SQLite database. No telemetry is intentionally transmitted to an external service by default. Webhook delivery is optional and only used when configured.

### 5. Modular engineering

Collection, validation, detection, storage, alert delivery, API access and presentation are separated into modules. This makes the code easier to test and allows individual components to evolve without putting the entire application into one script.

### 6. Practical operation

The project provides a command-line interface for database initialisation, one-shot sampling, continuous monitoring and historical data cleanup.

---

## Current capabilities

| Area | Current implementation |
|---|---|
| Host collection | CPU, memory, disk and network throughput |
| Operating-system support | Uses psutil and platform-aware disk selection |
| Sample validation | Required metrics, host, timezone, numeric values, finite values and percentage bounds |
| Univariate detection | Rolling median and MAD robust score |
| Multivariate detection | Regularised Mahalanobis distance |
| Baseline handling | Per-host rolling in-memory detector history and warm-up |
| Persistence | SQLite with JSON metric/evidence payloads |
| Database operation | SQLite WAL mode and indexes for host/time queries |
| Command line | init, sample, monitor, api and cleanup |
| HTTP API | Health, hosts, metrics, anomalies and sample ingestion |
| Dashboard | Streamlit metrics, host filter, charts and anomaly table |
| Dashboard refresh | Automatic refresh every five seconds |
| Notifications | Optional JSON webhook POST |
| Retention | Manual cleanup with a dry-run preview |
| Demo data | Deterministic labelled synthetic CSV generator |
| Tests | pytest suite for core modules and API |
| Static checks | Ruff |
| Continuous integration | GitHub Actions on Python 3.10, 3.11 and 3.12 |

The dashboard is an interface to the monitoring data; it is not required for the monitoring engine to collect and analyse samples. The monitor, API and dashboard can be run as separate processes.

---

## System architecture

Anomlytic follows a pipeline architecture:

    Local machine
        |
        v
    HostCollector
        |
        v
    Sample validation
        |
        v
    MonitoringEngine
        |
        +---------------------------+
        |                           |
        v                           v
    Rolling robust detector    Multivariate detector
        |                           |
        +-------------+-------------+
                      |
                      v
               Anomaly events
                      |
            +---------+---------+
            |                   |
            v                   v
        SQLite store       Webhook alerter
            |
       +----+----------------+
       |                     |
       v                     v
    FastAPI API          Streamlit dashboard

### Component responsibilities

#### Host collector

The host collector uses psutil to read local system information. It builds a timestamped MetricSample containing the hostname and a dictionary of numeric metrics.

Network counters are cumulative operating-system counters. The collector keeps the previous counters and monotonic timestamp in memory, then calculates throughput from the difference between consecutive readings.

#### Validation

The validation module checks incoming MetricSample objects before persistence or analysis. It ensures that the host is not empty, timestamps are timezone-aware, required metrics are present, values are numeric and finite, and percentage metrics are within the valid 0–100 range.

#### Monitoring engine

The MonitoringEngine coordinates collection, validation, persistence, detector updates, event persistence, webhook delivery and logging. It provides a one-cycle operation and a continuous monitoring loop.

#### Detectors

Detectors consume validated samples and may return an Anomaly object. Each detector has its own baseline state and detection method.

#### SQLite storage

The storage layer persists samples and anomaly events. Metric dictionaries and evidence dictionaries are encoded as JSON inside SQLite rows.

#### Alert delivery

The webhook alerter sends anomaly events as JSON over HTTP when a webhook URL is configured. It is disabled when the URL is empty.

#### FastAPI

The API exposes read endpoints for host names, metrics and anomaly events, a health endpoint, and an ingestion endpoint for validated samples.

#### Streamlit dashboard

The dashboard reads from the same SQLite database and presents recent host measurements, selectable metric charts and recorded anomalies. It refreshes automatically every five seconds.

---

## Monitoring data and metrics

The local collector currently records the following measurements.

| Metric | Meaning | Unit |
|---|---|---|
| cpu_percent | Current CPU utilisation | Percentage |
| memory_percent | Current physical memory utilisation | Percentage |
| memory_used_mb | Used physical memory | MiB |
| disk_percent | Utilisation of the selected disk/filesystem | Percentage |
| network_sent_kbps | Outbound network throughput since the previous collection | KiB/s |
| network_recv_kbps | Inbound network throughput since the previous collection | KiB/s |

The required metrics for sample validation are:

- cpu_percent
- memory_percent
- disk_percent

The remaining metrics are additional measurements collected by the local host collector. The current robust detector evaluates all supplied metrics except metric names beginning with network_bytes_. The multivariate detector currently uses CPU, memory and disk percentages.

### Network throughput calculation

Operating systems generally expose cumulative byte counters. A cumulative counter alone does not represent a rate.

Anomlytic calculates the rate between two collection cycles:

    throughput = (current_bytes - previous_bytes) / elapsed_seconds

The result is divided by 1024 to express the rate in KiB/s. A monotonic clock is used for elapsed time so that wall-clock adjustments do not distort the interval calculation.

The first collection has no previous counter to compare against, so network throughput starts at zero. Subsequent samples can calculate a rate.

### Host identity

The local collector uses the machine hostname as its host identifier. Detector history is maintained separately per host. The current release is intended for local-machine monitoring; it is not yet a complete distributed agent and multi-tenant monitoring system.

---

## Anomaly detection

Anomlytic uses two different statistical approaches. They answer related but distinct questions.

- **Univariate detection:** Is one measurement unusually far from its recent history?
- **Multivariate detection:** Is the combination of measurements unusual compared with previous combinations?

The detectors maintain rolling histories in memory. The persistent SQLite database stores observations and generated events, but the current implementation does not rebuild detector baselines from historical database records after a process restart.

### 1. Rolling median and MAD detector

The rolling robust detector evaluates each metric separately for each host.

It uses the median as its measure of central tendency and the median absolute deviation (MAD) as a robust measure of spread.

Given a history of observations:

    x1, x2, ..., xn

The baseline median is:

    m = median(x1, x2, ..., xn)

The median absolute deviation is:

    MAD = median(|xi - m|)

For a new observation x, the detector calculates:

    robust_z = |x - m| / (1.4826 * MAD)

The factor 1.4826 makes MAD comparable to standard deviation for normally distributed data.

#### Why median instead of mean?

The mean can be pulled strongly by extreme values. Imagine a machine whose recent CPU readings are:

    20, 21, 19, 20, 22, 21, 95

The value 95 can move the mean upward. The median remains representative of the central behaviour of the majority of the observations.

A detector that uses the median is therefore less sensitive to a few extreme observations contaminating its baseline.

#### Why MAD instead of standard deviation?

Standard deviation also reacts strongly to extreme values. MAD measures the typical absolute distance from the median and is more resistant to outliers.

This is useful in monitoring data, where a sudden spike should be treated as an event rather than allowed to distort the baseline too heavily.

#### Zero or near-zero MAD

A metric may remain constant for many observations, resulting in MAD equal to zero. Direct division by zero would be invalid.

Anomlytic applies a small scale floor when the calculated scale is extremely small:

    scale = max(1.4826 * MAD, small_floor)

The floor is based on the baseline magnitude, with an absolute minimum. This allows a change away from a constant baseline to receive a large score without dividing by zero.

#### Warm-up

The detector does not score a metric until enough prior observations have been collected. The default configured warm-up is 30 samples.

For each host and metric, a rolling deque stores up to the configured rolling-window size. Once full, older observations are automatically discarded as new ones arrive.

#### Threshold and severity

The default robust threshold is 3.5.

- A robust score at or above the threshold produces an anomaly.
- A score at or above twice the threshold is marked critical.
- Other detected events are marked warning.

The detector can include multiple unusual metrics in one event. Its event score is the highest robust score among the metrics that crossed the threshold.

### 2. Regularised Mahalanobis detector

A system can behave unusually even when no individual metric is extremely high or low.

Consider a simplified example:

- CPU usage is moderately high.
- Memory usage is moderately low.
- Disk utilisation is within its ordinary range.

Each value might appear acceptable when examined separately. However, the combination may be very different from the combinations previously observed.

The multivariate detector models the relationship between selected metrics and measures the distance of a new observation from the historical multivariate baseline.

For a vector of observations x, mean vector μ and covariance matrix Σ, Mahalanobis distance is:

    d = sqrt((x - μ)^T Σ^-1 (x - μ))

The covariance matrix represents both the spread of each metric and the relationships between metrics.

This is important because CPU and memory measurements, for example, may move together under some workloads. A distance measure that accounts for covariance can evaluate whether a combination is unusual relative to those relationships.

#### Regularisation

A covariance matrix can be close to singular, especially when metrics are strongly correlated or when the available history is limited.

Anomlytic adds a small regularisation term:

    Σ_regularised = Σ + λI

Where:

- Σ is the estimated covariance matrix.
- λ is the regularisation parameter.
- I is the identity matrix.

The implementation uses a regularised covariance matrix and a pseudoinverse when calculating the distance. This makes the calculation more stable in cases where a direct matrix inverse is unreliable.

#### Current multivariate configuration

The current detector uses:

- cpu_percent
- memory_percent
- disk_percent

Its default rolling window is at least 100 observations, and its warm-up is at least 40 observations. The detector's default distance threshold is 4.0 and its regularisation parameter is 0.001.

A score at or above the threshold produces an event. A score at or above 1.75 times the threshold is marked critical; otherwise the event is marked warning.

The multivariate history is maintained separately for each host.

### Warm-up and rolling windows

A detector needs historical observations before it can decide what is normal.

The warm-up period is the number of baseline samples required before scoring begins. During warm-up, samples are collected and stored, but the detector does not yet have enough history to make its normal comparison.

The rolling window controls how many recent observations are retained in detector memory.

A smaller window adapts more quickly to changes but can be less stable. A larger window provides more historical context but can take longer to adapt when the workload changes.

The robust and multivariate detectors have their own minimum and effective window requirements. The multivariate detector uses at least 100 observations for its configured window and at least 40 for warm-up, even when the general settings are lower.

### Severity and evidence

An anomaly event contains:

| Field | Description |
|---|---|
| timestamp | Time at which the anomaly was detected |
| host | Host identifier associated with the sample |
| detector | Detector that generated the event |
| score | Detector-specific anomaly score |
| severity | warning or critical |
| summary | Human-readable description |
| evidence | Metric-level details supporting the detection |

For the robust detector, evidence includes the observed value, baseline median and robust z-score for each metric that crossed the threshold.

For the multivariate detector, evidence includes the observed value, baseline mean and difference from the mean for each selected metric. The event score is the multivariate distance.

The evidence is intended to help a person investigate an event. It does not establish the root cause of the behaviour.

### Detection limitations

The current detectors are statistical baseline detectors, not a complete forecasting or root-cause-analysis system.

Important considerations include:

- **Seasonality:** The current rolling baselines do not explicitly model daily or weekly seasonal patterns.
- **Concept drift:** A workload that changes permanently may cause repeated alerts until the rolling baseline adapts.
- **Warm-up:** A detector needs enough observations before it can score a sample.
- **Process restarts:** Detector histories are currently in memory and are not reconstructed from the SQLite history on restart.
- **Host heterogeneity:** The current local collector monitors one machine; thresholds may not transfer between machines with different hardware and workloads.
- **Correlated measurements:** Covariance estimates depend on sufficient representative history.
- **Threshold calibration:** Defaults are starting points, not universal values for every workload.
- **False positives and false negatives:** No statistical detector can guarantee that every alert is meaningful or that every unusual event will be detected.

---

## Repository structure

The repository is organised as follows:

    anomlytic/
    ├── .github/
    │   └── workflows/
    │       └── ci.yml
    ├── dashboard/
    │   └── app.py
    ├── docs/
    │   ├── architecture.md
    │   ├── detection.md
    │   └── operations.md
    ├── scripts/
    │   └── generate_demo_data.py
    ├── src/
    │   └── anomlytic/
    │       ├── __init__.py
    │       ├── alerts.py
    │       ├── cli.py
    │       ├── config.py
    │       ├── engine.py
    │       ├── models.py
    │       ├── validation.py
    │       ├── api/
    │       │   ├── __init__.py
    │       │   └── app.py
    │       ├── collectors/
    │       │   ├── __init__.py
    │       │   └── host.py
    │       ├── detectors/
    │       │   ├── __init__.py
    │       │   ├── base.py
    │       │   ├── multivariate.py
    │       │   └── robust.py
    │       └── storage/
    │           ├── __init__.py
    │           └── sqlite.py
    ├── tests/
    │   ├── test_alerts.py
    │   ├── test_api.py
    │   ├── test_collector.py
    │   ├── test_engine.py
    │   ├── test_multivariate.py
    │   ├── test_robust_detector.py
    │   ├── test_storage.py
    │   └── test_validation.py
    ├── .env.example
    ├── .gitignore
    ├── CONTRIBUTING.md
    ├── LICENSE
    ├── pyproject.toml
    └── README.md

### Important modules

| Path | Responsibility |
|---|---|
| src/anomlytic/models.py | MetricSample and Anomaly domain models |
| src/anomlytic/config.py | Environment-backed application settings |
| src/anomlytic/validation.py | Input and metric validation |
| src/anomlytic/collectors/host.py | Local CPU, memory, disk and network collection |
| src/anomlytic/detectors/base.py | Common detector interface |
| src/anomlytic/detectors/robust.py | Rolling median/MAD anomaly detector |
| src/anomlytic/detectors/multivariate.py | Regularised Mahalanobis detector |
| src/anomlytic/storage/sqlite.py | SQLite persistence and retention cleanup |
| src/anomlytic/alerts.py | Optional webhook delivery |
| src/anomlytic/engine.py | Monitoring pipeline orchestration |
| src/anomlytic/cli.py | Command-line entry point |
| src/anomlytic/api/app.py | FastAPI application and routes |
| dashboard/app.py | Streamlit monitoring dashboard |
| scripts/generate_demo_data.py | Synthetic labelled time-series CSV generator |
| tests/ | Automated unit and API tests |
| docs/ | Architecture, detection and operational documentation |

---

## Requirements

- Python 3.10 or newer.
- pip.
- A supported operating system on which psutil can read host resource information.
- Internet access during installation to download Python dependencies.

The project uses the following main dependencies:

| Dependency | Purpose |
|---|---|
| psutil | Operating-system and host resource metrics |
| NumPy | Numerical arrays and covariance calculations |
| pandas | Dashboard data handling |
| python-dotenv | Loading local environment configuration |
| FastAPI | Optional HTTP API |
| Uvicorn | ASGI server for the API |
| Streamlit | Optional interactive dashboard |
| streamlit-autorefresh | Periodic dashboard refresh |
| Plotly | Dashboard visualisation dependency |
| requests | Dashboard HTTP dependency |
| pytest | Automated testing |
| Ruff | Linting and code quality checks |
| httpx | API testing support |

The API, dashboard and development dependencies are optional extras. The installation command below installs all three extras for the complete local development experience.

---

## Installation

### Windows

Open PowerShell and run:

    git clone https://github.com/sanjayragavendrakumaresan/anomlytic.git
    cd anomlytic

Create and activate a virtual environment:

    py -3 -m venv .venv
    .\.venv\Scripts\Activate.ps1

Upgrade pip and install the project with API, dashboard and development dependencies:

    python -m pip install --upgrade pip
    pip install -e ".[api,dashboard,dev]"

Initialise the database:

    anomlytic init

If PowerShell blocks activation because of the current execution policy, you can use the virtual environment's Python executable directly:

    .\.venv\Scripts\python.exe -m pip install -e ".[api,dashboard,dev]"
    .\.venv\Scripts\anomlytic.exe init

### Linux and macOS

Clone the repository:

    git clone https://github.com/sanjayragavendrakumaresan/anomlytic.git
    cd anomlytic

Create and activate a virtual environment:

    python3 -m venv .venv
    source .venv/bin/activate

Install the project:

    python -m pip install --upgrade pip
    pip install -e ".[api,dashboard,dev]"

Initialise the database:

    anomlytic init

---

## Configuration

Anomlytic loads environment variables from a local .env file using python-dotenv.

Start by copying the example configuration.

Windows PowerShell:

    Copy-Item .env.example .env

Linux and macOS:

    cp .env.example .env

The example configuration is:

    ANOMLYTIC_DB_PATH=./anomlytic.db
    ANOMLYTIC_API_HOST=127.0.0.1
    ANOMLYTIC_API_PORT=8000
    ANOMLYTIC_INTERVAL_SECONDS=5
    ANOMLYTIC_WARMUP_SAMPLES=30
    ANOMLYTIC_ROLLING_WINDOW=60
    ANOMLYTIC_Z_THRESHOLD=3.5
    ANOMLYTIC_WEBHOOK_URL=

### Configuration reference

| Variable | Default | Description |
|---|---:|---|
| ANOMLYTIC_DB_PATH | ./anomlytic.db | Path to the SQLite database |
| ANOMLYTIC_API_HOST | 127.0.0.1 | Interface address used by the API |
| ANOMLYTIC_API_PORT | 8000 | API listening port |
| ANOMLYTIC_INTERVAL_SECONDS | 5 | Default delay between monitoring cycles |
| ANOMLYTIC_WARMUP_SAMPLES | 30 | General robust detector warm-up sample count |
| ANOMLYTIC_ROLLING_WINDOW | 60 | General robust detector rolling history size |
| ANOMLYTIC_Z_THRESHOLD | 3.5 | Robust detector anomaly threshold |
| ANOMLYTIC_WEBHOOK_URL | empty | Optional destination for anomaly webhook POST requests |

### Configuration validation

The settings object validates important values when configuration is loaded:

- Monitoring interval must be positive.
- Warm-up sample count must be at least 5.
- Rolling window must be greater than or equal to the warm-up count.
- Robust z-score threshold must be positive.
- API port must be between 1 and 65535.

The multivariate detector has its own minimum effective window and warm-up values, as described in the detection section.

Do not commit a real .env file containing private webhook URLs or credentials. The repository includes .env.example as a safe configuration template.

---

## Running Anomlytic

Anomlytic components can run independently in separate terminals. The monitor is responsible for collecting and analysing observations. The API and dashboard read the resulting database.

### 1. Initialise the database

    anomlytic init

This creates or checks the SQLite database schema and reports the resolved database path.

### 2. Collect one sample

    anomlytic sample

This collects one local host sample, validates it, stores it and sends it through the configured detectors. The command prints the generated anomaly events and latest stored sample.

The first sample will not necessarily produce an anomaly because the detectors require historical warm-up observations.

### 3. Start continuous monitoring

    anomlytic monitor --interval 5

The monitor collects and analyses samples continuously, with a five-second interval in this example.

If no interval is supplied, the configured ANOMLYTIC_INTERVAL_SECONDS value is used.

Stop the process with Ctrl+C.

The monitoring loop logs collection-cycle failures and continues running. This is intended to prevent one failed cycle from terminating the entire monitoring session.

### 4. Start the API

In a separate terminal, with the virtual environment activated:

    anomlytic api

The API uses the configured host and port. By default it is available at:

- API base URL: http://127.0.0.1:8000
- Interactive Swagger documentation: http://127.0.0.1:8000/docs
- Health endpoint: http://127.0.0.1:8000/health

The API requires the api optional dependency group.

You can override the host and port for a particular run:

    anomlytic api --host 127.0.0.1 --port 8001

Do not expose the current ingestion API to an untrusted network. Authentication and TLS are not implemented in this release.

### 5. Start the dashboard

In another terminal:

    streamlit run dashboard/app.py

Open:

    http://localhost:8501

The dashboard currently provides:

- A host selector with an All hosts option.
- Latest CPU, memory and disk utilisation metrics.
- A sample count for the selected host scope.
- Selectable time-series charts.
- A table of recorded anomaly events.
- Automatic refresh every five seconds.
- The resolved SQLite database path and latest sample timestamp.

The dashboard reads the SQLite database directly. It does not need the FastAPI server to be running.

### Suggested terminal layout

For the full local experience, use three terminals:

| Terminal | Command | Purpose |
|---|---|---|
| 1 | anomlytic monitor --interval 5 | Collect and analyse host telemetry |
| 2 | anomlytic api | Serve HTTP API endpoints |
| 3 | streamlit run dashboard/app.py | Display the monitoring dashboard |

The monitor should be running before expecting new observations to appear.

---

## Command-line reference

The installed command-line entry point is named anomlytic.

| Command | Purpose |
|---|---|
| anomlytic init | Initialise or check the SQLite schema |
| anomlytic sample | Collect and process one sample |
| anomlytic monitor | Run continuous monitoring |
| anomlytic monitor --interval 5 | Run monitoring with a five-second interval |
| anomlytic api | Start the HTTP API |
| anomlytic api --host 127.0.0.1 --port 8001 | Start the API with a custom host and port |
| anomlytic cleanup --days 30 --dry-run | Preview records older than 30 days |
| anomlytic cleanup --days 30 | Delete records older than 30 days |

### Cleanup command

The cleanup command provides manual retention management.

Preview the number of old samples and anomaly events:

    anomlytic cleanup --days 30 --dry-run

Delete records older than 30 days:

    anomlytic cleanup --days 30

Choose a different retention period:

    anomlytic cleanup --days 7 --dry-run
    anomlytic cleanup --days 7

The number of days must be at least one. The dry-run option counts eligible records without deleting them. Cleanup is not automatic; monitoring does not silently remove historical data.

---

## HTTP API reference

The API is implemented with FastAPI and uses the configured SQLite database.

Base URL by default:

    http://127.0.0.1:8000

### GET /health

Checks whether the API process is responding.

Example response:

    {
      "status": "ok",
      "service": "anomlytic"
    }

### GET /hosts

Returns the distinct host identifiers present in the samples table.

Example response:

    {
      "items": [
        "workstation"
      ]
    }

### GET /metrics

Returns recent metric observations.

Query parameters:

| Parameter | Default | Constraints | Description |
|---|---:|---|---|
| limit | 200 | 1–5000 | Maximum number of observations |
| host | none | Up to 255 characters | Optional host filter |

Example:

    GET /metrics?limit=100

Filter by host:

    GET /metrics?limit=100&host=workstation

The response contains an items array. Each item includes a timestamp, host and the stored metric fields.

### GET /anomalies

Returns recent anomaly events.

Query parameters:

| Parameter | Default | Constraints | Description |
|---|---:|---|---|
| limit | 100 | 1–1000 | Maximum number of events |
| host | none | Up to 255 characters | Optional host filter |

Example:

    GET /anomalies?limit=50

Filter by host:

    GET /anomalies?limit=50&host=workstation

The response contains an items array of anomaly records, including their evidence.

### POST /ingest

Accepts a metric sample and stores it after validation.

Example request:

    {
      "timestamp": "2026-12-22T10:30:00+00:00",
      "host": "workstation",
      "metrics": {
        "cpu_percent": 42.5,
        "memory_percent": 61.2,
        "disk_percent": 72.0,
        "memory_used_mb": 8192.0,
        "network_sent_kbps": 120.0,
        "network_recv_kbps": 350.0
      }
    }

Example success response:

    {
      "accepted": true,
      "sample_id": 1
    }

A successful ingestion returns HTTP 202 Accepted.

The endpoint validates the timestamp, host and metric payload before inserting the sample. Required metrics are CPU, memory and disk percentages. Percentage values must be between 0 and 100.

**Important implementation detail:** The current ingestion endpoint stores the accepted sample. It does not run that externally ingested sample through the in-process monitoring engine's detector instances. It is therefore a validated storage endpoint, not yet a complete remote-agent detection pipeline.

### Interactive API documentation

When the API is running, open:

    http://127.0.0.1:8000/docs

FastAPI generates interactive documentation from the endpoint definitions.

---

## Webhook notifications

Anomlytic includes an optional webhook alerter.

To enable it, set ANOMLYTIC_WEBHOOK_URL in the local .env file:

    ANOMLYTIC_WEBHOOK_URL=https://your-endpoint.example/webhook

The configured endpoint receives a JSON POST for detected anomaly events.

The event payload follows the anomaly model and contains:

- timestamp
- host
- detector
- score
- severity
- summary
- evidence

Webhook delivery is disabled when the URL is empty.

The alerter uses a bounded timeout. Delivery failures are logged and do not stop the monitoring engine. The current implementation is best-effort delivery; it does not provide a durable retry queue, delivery history, acknowledgement tracking or notification deduplication.

Use HTTPS for real webhook endpoints and keep any private endpoint URL or secret out of source control.

---

## SQLite storage and retention

The default database path is:

    ./anomlytic.db

The path can be changed with ANOMLYTIC_DB_PATH.

SQLite is used because the current release is local-first and does not require a separate database server.

### Samples table

The samples table stores:

| Column | Description |
|---|---|
| id | Auto-incrementing row identifier |
| timestamp | Sample timestamp |
| host | Host identifier |
| metrics_json | JSON-encoded metric dictionary |

### Anomalies table

The anomalies table stores:

| Column | Description |
|---|---|
| id | Auto-incrementing row identifier |
| timestamp | Detection timestamp |
| host | Host identifier |
| detector | Detector identifier |
| score | Numeric anomaly score |
| severity | warning or critical |
| summary | Human-readable event summary |
| evidence_json | JSON-encoded evidence dictionary |

### Database behaviour

The SQLite store:

- Enables Write-Ahead Logging (WAL) mode.
- Creates indexes for host and timestamp access.
- Uses parameterised SQL statements for query values.
- Uses short-lived connections for individual operations.
- Returns recent samples in chronological order.
- Supports optional host filters.
- Applies upper bounds to recent-record query limits.
- Stores metric and evidence dictionaries as JSON.

### Data retention

Historical records can be removed using the cleanup command. Both samples and anomaly events older than the supplied cutoff are considered.

The cleanup operation supports a dry-run preview. It is manual and does not run automatically in the background.

Keep database files out of Git. A monitoring database can contain machine names, timestamps and usage patterns that should not be published as source code.

---

## Synthetic demo data

The repository includes a deterministic synthetic time-series data generator:

    python scripts/generate_demo_data.py

By default, it writes:

    data/demo_metrics.csv

The generated CSV includes:

- timestamp
- cpu_percent
- memory_percent
- disk_percent
- label

The default generator creates 720 rows and uses a fixed random seed for reproducibility.

The synthetic series contains several labelled behaviours:

| Label | Synthetic behaviour |
|---|---|
| normal | Baseline variation with noise |
| spike | A short CPU spike |
| gradual_drift | A gradual increase in memory usage |
| multivariate_shift | A combined CPU and memory change |

The generator is useful for creating repeatable example data and exploring time-series behaviour. It is not a public benchmark dataset, and the current generator does not automatically import its CSV into the live monitoring database or run a benchmark report.

---

## Testing and code quality

The project uses pytest for automated tests and Ruff for linting.

Install the development dependencies:

    pip install -e ".[dev]"

Run the test suite:

    pytest

Run Ruff:

    ruff check .

### Test coverage areas

The test suite includes tests for:

| Test module | Area |
|---|---|
| test_validation.py | Metric sample validation and invalid inputs |
| test_robust_detector.py | Rolling robust detector behaviour |
| test_multivariate.py | Multivariate anomaly detection |
| test_storage.py | SQLite sample and anomaly persistence, filters and retention |
| test_engine.py | Monitoring engine orchestration |
| test_alerts.py | Webhook alert delivery behaviour |
| test_api.py | API endpoints and ingestion |
| test_collector.py | Host collector behaviour |

### Continuous integration

GitHub Actions runs the test and lint workflow on:

- Python 3.10
- Python 3.11
- Python 3.12

The workflow installs the development extras, runs pytest and runs Ruff. It is triggered by pushes and pull requests.

CI is intended to catch compatibility and quality issues across the supported Python versions. The status of a particular run should be checked on GitHub rather than assumed from the existence of the workflow.

---

## How a monitoring cycle works

A typical monitoring cycle proceeds as follows:

1. The engine asks HostCollector to read local system metrics.
2. The collector builds a MetricSample with a UTC timestamp and hostname.
3. The validation module checks the sample.
4. The SQLite store persists the sample.
5. The rolling robust detector evaluates each eligible metric against its per-host rolling history.
6. The multivariate detector evaluates the selected metric vector against its per-host covariance baseline.
7. Each detector that identifies an anomaly returns an Anomaly object.
8. The engine persists each generated anomaly event.
9. The engine passes the event to the configured webhook alerter.
10. The event is logged and becomes available to the API and dashboard through SQLite.

The detector histories are updated as samples arrive. They are in-memory state, whereas observations and anomaly events are persistent SQLite records.

---

## Design decisions

### Why Python?

Python provides a mature ecosystem for system monitoring, numerical computing, data analysis, API development and testing. It allows the project to combine host collection, statistical detection and service interfaces without requiring separate implementations in multiple languages.

### Why psutil?

psutil provides a cross-platform interface to common host metrics such as CPU, memory, disk and network counters. This keeps operating-system-specific collection details out of the detection logic.

### Why SQLite?

SQLite is simple to deploy and suitable for a local-first tool. It avoids requiring a separately managed database service for the current single-machine use case.

### Why two detectors?

The robust detector is designed to identify unusual individual values. The multivariate detector is designed to identify unusual combinations. Their results complement one another and provide different kinds of evidence.

### Why keep the dashboard separate?

The monitoring engine should continue to work without a graphical interface. Keeping the dashboard separate allows the collector and detectors to run headlessly and allows other interfaces to consume the same stored data.

### Why use a CLI?

The CLI makes the system scriptable and provides direct access to operational tasks such as initialisation, sampling, monitoring, API startup and data cleanup.

---

## Security, privacy and operational notes

Anomlytic is currently intended for local development and local-machine monitoring.

- The collector reads local host metrics.
- The SQLite database is stored locally by default.
- No telemetry is sent to an external service unless webhook delivery is configured.
- The API binds to 127.0.0.1 by default.
- The current API ingestion endpoint does not implement authentication.
- TLS termination, user authentication, authorisation, rate limiting, tenant isolation and remote-agent trust are not implemented.
- Do not expose the API to an untrusted network in its current form.
- Do not commit .env files, webhook secrets, database files or private telemetry.
- Use HTTPS for webhook destinations.
- Treat anomaly evidence as diagnostic information, not proof of a root cause.

For a future distributed deployment, the API and ingestion architecture will need a proper security model before being exposed to remote machines.

---

## Troubleshooting

### The dashboard says there are no observations

Start the monitoring process:

    anomlytic monitor --interval 5

Confirm that the monitor and dashboard are using the same working directory and database path. If ANOMLYTIC_DB_PATH is set, make sure both processes load the same .env configuration.

### The first CPU or network measurement looks unusual

The first CPU measurement can be near zero because psutil needs an interval between readings to calculate utilisation. Network throughput also begins at zero because the collector needs two counter readings to calculate a rate.

Allow subsequent monitoring cycles before interpreting these initial values.

### No anomaly appears immediately

This is expected during detector warm-up. The robust detector needs its configured warm-up history. The multivariate detector has a minimum warm-up of 40 observations.

A detector also only reports events that cross its configured threshold.

### The API command reports a missing dependency

Install the API extra:

    pip install -e ".[api]"

### The dashboard command reports a missing dependency

Install the dashboard extra:

    pip install -e ".[dashboard]"

For the complete local setup:

    pip install -e ".[api,dashboard,dev]"

### The database is growing

Preview records older than 30 days:

    anomlytic cleanup --days 30 --dry-run

If the counts are expected, perform the cleanup:

    anomlytic cleanup --days 30

### The API is not reachable

Check that the API process is running and that the configured host and port match the URL being opened. The default address is 127.0.0.1:8000.

### Monitoring stops producing observations

Check the monitor terminal for logged collection-cycle errors. The engine logs exceptions and continues attempting later cycles, so the error output can help identify a collector or storage issue.

---

## Current limitations

The following are limitations of the current implementation, not claims about completed features:

1. **Local host only:** The current collector monitors the machine running the process. A distributed fleet of remote agents is not implemented.
2. **No process-level attribution:** Metrics are host-level aggregates. The project does not yet identify which process caused a CPU, memory or network anomaly.
3. **In-memory detector baselines:** Detector histories are not reconstructed from persisted samples after a restart.
4. **No explicit seasonal model:** Daily and weekly seasonality are not modelled.
5. **No automatic threshold tuning:** Thresholds are configurable but require workload-specific calibration.
6. **No root-cause diagnosis:** Anomaly evidence helps investigation but does not prove causality.
7. **No durable webhook queue:** Webhook delivery is best-effort and does not include persistent retries or delivery tracking.
8. **No API authentication:** The API should remain on loopback unless protected by an appropriate security layer.
9. **Ingestion and detection are separate:** The API ingestion endpoint validates and stores samples but does not currently feed them into the live engine's detector instances.
10. **No benchmark evaluation pipeline:** The synthetic generator creates labelled examples, but automated benchmark metrics and public-dataset comparisons are not yet implemented.
11. **Manual retention only:** Cleanup is available as a CLI command and is not scheduled automatically.
12. **No graphical configuration interface:** Configuration is currently environment-based.

These boundaries are documented to distinguish the working v0.1.0 functionality from future engineering work.

---

## Roadmap

The following are potential development directions. They should be treated as planned work, not as features already available.

### Monitoring and collection

- Process-level CPU, memory and network attribution.
- More detailed disk I/O and system performance metrics.
- Configurable metric selection.
- Remote host agents.
- Multi-host monitoring and host grouping.
- Agent health and heartbeat reporting.

### Detection and analytics

- Persistent baseline recovery after restart.
- Seasonal and time-of-day-aware baselines.
- Change-point and drift detection.
- Adaptive threshold calibration.
- Alert deduplication and event correlation.
- Detection evaluation against public labelled datasets.
- Precision, recall, F1-score and false-positive analysis.
- Better anomaly explanations and historical comparisons.

### Reliability and operations

- Durable webhook delivery and retries.
- Additional notification integrations.
- API authentication and authorisation.
- Secure remote ingestion with TLS.
- Configurable retention policies and scheduled cleanup.
- Structured logs and health diagnostics.
- Database backup and export tools.

### Interface and visualisation

- A more complete monitoring interface.
- Host comparison and filtering.
- Anomaly timelines and event details.
- Baseline overlays and detector-score visualisations.
- Configuration and operational status views.

---

## Contributing

Contributions, bug reports and suggestions are welcome.

Before opening a pull request:

1. Create a virtual environment.
2. Install development dependencies with pip install -e ".[dev]".
3. Add or update tests for changed behaviour.
4. Run pytest.
5. Run ruff check .
6. Keep detector outputs explainable and avoid describing correlation as causation.
7. Do not commit secrets, production telemetry or large raw datasets.
8. Keep collectors isolated from detector logic and validate incoming samples.

For bug reports, include the operating system, Python version, relevant configuration with secrets removed, and a small reproducible example.

See CONTRIBUTING.md for the repository's contribution notes.

---

## License

Anomlytic is distributed under the MIT License. See LICENSE for the complete license text.

---

## Project links

- **Repository:** https://github.com/sanjayragavendrakumaresan/anomlytic
- **Issues and bug reports:** https://github.com/sanjayragavendrakumaresan/anomlytic/issues
- **Source code:** https://github.com/sanjayragavendrakumaresan/anomlytic/tree/main/src
- **Documentation:** https://github.com/sanjayragavendrakumaresan/anomlytic/tree/main/docs

**Anomlytic — observe the baseline, detect the deviation, preserve the evidence.**
