# Architecture

Anomlytic separates collection, validation, detection, persistence, alert delivery and presentation.

1. **Collector** — psutil reads local host metrics; network counters are converted to throughput rates.
2. **Validation** — rejects missing, non-finite, incorrectly typed or impossible percentage values.
3. **Detectors** — online rolling detectors maintain in-memory baselines per host.
4. **Storage** — SQLite stores raw observations and anomaly evidence with WAL mode and indexes.
5. **Alerts** — optional webhook receives JSON anomaly payloads; disabled by default.
6. **Interfaces** — FastAPI provides read endpoints and validated sample ingestion; Streamlit reads the same database.

The first release monitors only the machine running the agent. The ingestion route has no authentication; keep the API bound to loopback. Multi-host production ingestion requires authentication, TLS, quotas and tenant isolation.
