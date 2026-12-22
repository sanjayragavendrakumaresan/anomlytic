from datetime import datetime, timezone

import pytest

from anomlytic.models import MetricSample
from anomlytic.validation import validate_sample


def sample(metrics=None, timestamp=None):
    return MetricSample(
        timestamp or datetime.now(timezone.utc),
        "test-host",
        metrics or {"cpu_percent": 10, "memory_percent": 20, "disk_percent": 30},
    )


def test_valid_sample_passes():
    validate_sample(sample())


def test_missing_required_metric_fails():
    with pytest.raises(ValueError, match="missing required"):
        validate_sample(sample({"cpu_percent": 10, "memory_percent": 20}))


def test_percentage_out_of_range_fails():
    with pytest.raises(ValueError, match="between 0 and 100"):
        validate_sample(sample({"cpu_percent": 101, "memory_percent": 20, "disk_percent": 30}))


def test_nan_is_rejected():
    with pytest.raises(ValueError, match="finite"):
        validate_sample(sample({"cpu_percent": float("nan"), "memory_percent": 20, "disk_percent": 30}))


def test_naive_timestamp_is_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        validate_sample(sample(timestamp=datetime(2026, 1, 1)))
