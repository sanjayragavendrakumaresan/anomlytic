from datetime import datetime, timedelta, timezone

from anomlytic.detectors.multivariate import MultivariateDetector
from anomlytic.models import MetricSample


def sample(index, cpu, memory, disk):
    return MetricSample(
        datetime.now(timezone.utc) + timedelta(seconds=index),
        "host-a",
        {"cpu_percent": cpu, "memory_percent": memory, "disk_percent": disk},
    )


def test_multivariate_detector_warms_up_without_alerts():
    detector = MultivariateDetector(warmup=20, window=30)
    for index in range(20):
        assert detector.update(sample(index, 30 + index % 2, 40 + index % 2, 50 + index % 2)) is None


def test_multivariate_detector_detects_unusual_combination():
    detector = MultivariateDetector(warmup=30, window=50, threshold=4)
    for index in range(40):
        detector.update(sample(index, 30 + index % 2, 40 + index % 2, 50 + index % 2))
    event = detector.update(sample(41, 30, 46, 50))
    assert event is not None
    assert event.detector == "multivariate_mahalanobis"


def test_multivariate_detector_isolated_by_host():
    detector = MultivariateDetector(warmup=10, window=20)
    for index in range(15):
        detector.update(sample(index, 30, 40, 50))
    other = MetricSample(
        datetime.now(timezone.utc), "host-b",
        {"cpu_percent": 99, "memory_percent": 1, "disk_percent": 99},
    )
    assert detector.update(other) is None


def test_warm_start_skips_incomplete_and_non_finite_vectors():
    detector = MultivariateDetector(warmup=10, window=20)
    valid = sample(0, 20.0, 40.0, 50.0)
    non_finite = sample(1, 30.0, float("nan"), 60.0)
    incomplete = MetricSample(
        datetime.now(timezone.utc), "host-a",
        {"cpu_percent": 30.0, "memory_percent": 40.0},
    )

    detector.warm_start([valid, non_finite, incomplete])

    assert len(detector.history["host-a"]) == 1
    assert detector.history["host-a"][0].tolist() == [20.0, 40.0, 50.0]
