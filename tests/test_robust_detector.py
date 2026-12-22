from datetime import datetime, timedelta, timezone

from anomlytic.detectors.robust import RollingRobustDetector
from anomlytic.models import MetricSample


def make_sample(index, cpu):
    return MetricSample(
        datetime.now(timezone.utc) + timedelta(seconds=index),
        "host-a",
        {"cpu_percent": cpu, "memory_percent": 40.0, "disk_percent": 50.0},
    )


def test_detector_waits_for_warmup_then_flags_spike():
    detector = RollingRobustDetector(window=20, warmup=10, threshold=3.5)
    for index in range(12):
        assert detector.update(make_sample(index, 30.0)) is None
    event = detector.update(make_sample(13, 95.0))
    assert event is not None
    assert event.severity in {"warning", "critical"}
    assert "cpu_percent" in event.evidence


def test_detector_does_not_flag_constant_baseline():
    detector = RollingRobustDetector(window=20, warmup=10, threshold=3.5)
    for index in range(30):
        assert detector.update(make_sample(index, 30.0)) is None


def test_network_counters_are_not_scored():
    detector = RollingRobustDetector(window=20, warmup=5, threshold=3.5)
    for index in range(10):
        sample = make_sample(index, 30.0)
        sample.metrics["network_bytes_sent"] = float(index * 10_000_000)
        assert detector.update(sample) is None


def test_warm_start_ignores_non_finite_and_non_numeric_values():
    detector = RollingRobustDetector(window=10, warmup=5)
    sample = MetricSample(
        datetime.now(timezone.utc), "host-a",
        {
            "cpu_percent": 25.0,
            "memory_percent": float("nan"),
            "disk_percent": float("inf"),
            "temperature": "unknown",
            "is_busy": True,
        },
    )

    detector.warm_start([sample])

    assert list(detector.history[("host-a", "cpu_percent")]) == [25.0]
    assert ("host-a", "memory_percent") not in detector.history
    assert ("host-a", "disk_percent") not in detector.history
    assert ("host-a", "temperature") not in detector.history
    assert ("host-a", "is_busy") not in detector.history
