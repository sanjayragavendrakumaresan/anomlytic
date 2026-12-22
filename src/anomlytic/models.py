"""Typed domain models shared by collectors, detectors, and storage."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class MetricSample:
    timestamp: datetime
    host: str
    metrics: dict[str, float]

    def to_record(self) -> dict[str, Any]:
        return {"timestamp": self.timestamp.isoformat(), "host": self.host, **self.metrics}


@dataclass(frozen=True)
class Anomaly:
    timestamp: datetime
    host: str
    detector: str
    score: float
    severity: str
    summary: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["timestamp"] = self.timestamp.isoformat()
        return result
