"""Read API and validated sample-ingestion endpoint."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from anomlytic.config import settings
from anomlytic.models import MetricSample
from anomlytic.storage.sqlite import SQLiteStore
from anomlytic.validation import validate_sample

app = FastAPI(
    title="Anomlytic API", version="0.1.0",
    description="Local monitoring observations and anomaly evidence.",
)
store = SQLiteStore(settings.db_path)


class SampleIn(BaseModel):
    timestamp: datetime
    host: str = Field(min_length=1, max_length=255)
    metrics: dict[str, float]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "anomlytic"}


@app.get("/hosts")
def hosts() -> dict[str, list[str]]:
    return {"items": store.hosts()}


@app.get("/metrics")
def metrics(
    limit: int = Query(200, ge=1, le=5000),
    host: str | None = Query(default=None, max_length=255),
) -> dict[str, list[dict[str, Any]]]:
    return {"items": store.recent_samples(limit, host)}


@app.get("/anomalies")
def anomalies(
    limit: int = Query(100, ge=1, le=1000),
    host: str | None = Query(default=None, max_length=255),
) -> dict[str, list[dict[str, Any]]]:
    return {"items": store.recent_anomalies(limit, host)}


@app.post("/ingest", status_code=202)
def ingest(payload: SampleIn) -> dict[str, Any]:
    sample = MetricSample(payload.timestamp, payload.host, payload.metrics)
    try:
        validate_sample(sample)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    record_id = store.add_sample(sample)
    return {"accepted": True, "sample_id": record_id}
