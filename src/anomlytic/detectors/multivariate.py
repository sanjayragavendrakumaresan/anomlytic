"""Regularised Mahalanobis-distance detector for unusual metric combinations."""
from __future__ import annotations

from collections import deque
from collections.abc import Iterable

import numpy as np

from anomlytic.models import Anomaly, MetricSample


class MultivariateDetector:
    """Detect unusual combinations using a rolling covariance estimate."""

    def __init__(
        self,
        metrics: tuple[str, ...] = ("cpu_percent", "memory_percent", "disk_percent"),
        window: int = 200,
        warmup: int = 40,
        threshold: float = 4.0,
        regularisation: float = 1e-3,
    ) -> None:
        if window < warmup or warmup < len(metrics) + 2:
            raise ValueError("window must be >= warmup and warmup must exceed metric count")
        if threshold <= 0 or regularisation <= 0:
            raise ValueError("threshold and regularisation must be positive")
        self.metrics, self.window, self.warmup = metrics, window, warmup
        self.threshold, self.regularisation = threshold, regularisation
        self.history: dict[str, deque[np.ndarray]] = {}

    def warm_start(self, samples: Iterable[MetricSample]) -> None:
        """Load complete finite metric vectors without emitting anomalies."""
        for sample in samples:
            if not all(metric in sample.metrics for metric in self.metrics):
                continue
            raw_values = [sample.metrics[name] for name in self.metrics]
            if any(isinstance(value, bool) for value in raw_values):
                continue
            try:
                values = np.asarray(raw_values, dtype=float)
            except (TypeError, ValueError):
                continue
            if not np.isfinite(values).all():
                continue
            history = self.history.setdefault(sample.host, deque(maxlen=self.window))
            history.append(values)

    def update(self, sample: MetricSample) -> Anomaly | None:
        if not all(metric in sample.metrics for metric in self.metrics):
            return None
        values = np.array([sample.metrics[name] for name in self.metrics], dtype=float)
        history = self.history.setdefault(sample.host, deque(maxlen=self.window))
        event = None
        if len(history) >= self.warmup:
            matrix = np.vstack(history)
            center = matrix.mean(axis=0)
            covariance = np.atleast_2d(np.cov(matrix, rowvar=False))
            covariance += np.eye(len(self.metrics)) * self.regularisation
            delta = values - center
            distance = float(np.sqrt(max(
                0.0, delta @ np.linalg.pinv(covariance) @ delta
            )))
            if distance >= self.threshold:
                evidence = {
                    name: {
                        "observed": float(value),
                        "baseline_mean": float(mean),
                        "difference": float(value - mean),
                    }
                    for name, value, mean in zip(self.metrics, values, center)
                }
                severity = "critical" if distance >= self.threshold * 1.75 else "warning"
                event = Anomaly(
                    sample.timestamp, sample.host, "multivariate_mahalanobis", distance,
                    severity, "Unusual combination of monitored metrics", evidence,
                )
        history.append(values)
        return event
