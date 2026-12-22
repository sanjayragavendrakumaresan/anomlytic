"""Validation for incoming time-series observations."""
from __future__ import annotations

import math

from anomlytic.models import MetricSample

REQUIRED_METRICS = {"cpu_percent", "memory_percent", "disk_percent"}
PERCENT_METRICS = {"cpu_percent", "memory_percent", "disk_percent"}


def validate_sample(sample: MetricSample) -> None:
    if not sample.host or not sample.host.strip():
        raise ValueError("sample host cannot be empty")
    if sample.timestamp.tzinfo is None:
        raise ValueError("sample timestamp must be timezone-aware")
    missing = REQUIRED_METRICS - sample.metrics.keys()
    if missing:
        raise ValueError(f"missing required metrics: {', '.join(sorted(missing))}")
    for name, value in sample.metrics.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"metric {name!r} must be numeric")
        if not math.isfinite(float(value)):
            raise ValueError(f"metric {name!r} must be finite")
    for name in PERCENT_METRICS:
        if not 0 <= float(sample.metrics[name]) <= 100:
            raise ValueError(f"metric {name!r} must be between 0 and 100")
