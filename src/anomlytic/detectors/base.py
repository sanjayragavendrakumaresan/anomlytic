"""Common detector interface."""
from __future__ import annotations

from abc import ABC, abstractmethod

from anomlytic.models import Anomaly, MetricSample


class Detector(ABC):
    @abstractmethod
    def update(self, sample: MetricSample) -> Anomaly | None:
        """Consume one sample and return an anomaly when evidence crosses threshold."""
