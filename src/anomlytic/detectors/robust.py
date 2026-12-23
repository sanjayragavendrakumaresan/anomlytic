"""Online rolling median/MAD detector."""
from __future__ import annotations

import math
from collections import defaultdict, deque
from collections.abc import Iterable
from statistics import median

from anomlytic.detectors.base import Detector
from anomlytic.models import Anomaly, MetricSample


class RollingRobustDetector(Detector):
    """Detect point anomalies using a rolling robust z-score per metric."""

    def __init__(self, window: int = 60, warmup: int = 20, threshold: float = 3.5) -> None:
        if window < warmup or warmup < 5 or threshold <= 0:
            raise ValueError("require window >= warmup >= 5 and threshold > 0")
        self.window, self.warmup, self.threshold = window, warmup, threshold
        self.history: dict[tuple[str, str], deque[float]] = defaultdict(
            lambda: deque(maxlen=window)
        )

    def warm_start(self, samples: Iterable[MetricSample]) -> None:
        """Load finite numeric historical values without evaluating them as observations."""
        for sample in samples:
            for metric, raw_value in sample.metrics.items():
                if metric.startswith("network_bytes_") or isinstance(raw_value, bool):
                    continue
                if not isinstance(raw_value, (int, float)) or not math.isfinite(raw_value):
                    continue
                self.history[(sample.host, metric)].append(float(raw_value))

    def update(self, sample: MetricSample) -> Anomaly | None:
        evidence: dict[str, dict[str, float]] = {}
        max_score = 0.0
        for metric, raw_value in sample.metrics.items():
            if metric.startswith("network_bytes_"):
                continue
            value = float(raw_value)
            values = self.history[(sample.host, metric)]
            if len(values) >= self.warmup:
                center = median(values)
                mad = median(abs(item - center) for item in values)
                scale = 1.4826 * mad
                if scale < 1e-9:
                    scale = max(abs(center) * 1e-6, 1e-6)
                score = abs(value - center) / scale
                if score >= self.threshold:
                    evidence[metric] = {
                        "observed": value,
                        "baseline_median": float(center),
                        "robust_z": float(score),
                    }
                    max_score = max(max_score, score)
            values.append(value)
        if not evidence:
            return None
        severity = "critical" if max_score >= self.threshold * 2 else "warning"
        names = ", ".join(sorted(evidence))
        return Anomaly(
            sample.timestamp, sample.host, "rolling_robust", float(max_score), severity,
            f"Unusual values detected in: {names}", evidence,
        )
