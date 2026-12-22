"""Coordinates collection, validation, detection, alerting and persistence."""
from __future__ import annotations

import logging
import time
from threading import Event

from anomlytic.alerts import WebhookAlerter
from anomlytic.collectors.host import HostCollector
from anomlytic.config import Settings, settings
from anomlytic.detectors.multivariate import MultivariateDetector
from anomlytic.detectors.robust import RollingRobustDetector
from anomlytic.storage.sqlite import SQLiteStore
from anomlytic.validation import validate_sample

logger = logging.getLogger(__name__)


class MonitoringEngine:
    def __init__(
        self,
        config: Settings = settings,
        collector: HostCollector | None = None,
        store: SQLiteStore | None = None,
        alerter: WebhookAlerter | None = None,
    ) -> None:
        self.config = config
        self.collector = collector or HostCollector()
        self.store = store or SQLiteStore(config.db_path)
        self.alerter = alerter or WebhookAlerter(config.webhook_url)
        self.robust = RollingRobustDetector(
            config.rolling_window, config.warmup_samples, config.z_threshold
        )
        self.multivariate = MultivariateDetector(
            window=max(config.rolling_window, 100),
            warmup=max(config.warmup_samples, 40),
        )

    def collect_once(self) -> list[dict]:
        sample = self.collector.collect()
        validate_sample(sample)
        self.store.add_sample(sample)
        events = []
        for detector in (self.robust, self.multivariate):
            anomaly = detector.update(sample)
            if anomaly:
                self.store.add_anomaly(anomaly)
                events.append(anomaly.to_dict())
                self.alerter.send(anomaly)
                logger.warning("%s: %s", anomaly.severity.upper(), anomaly.summary)
        return events

    def run_forever(self, stop: Event | None = None, interval: float | None = None) -> None:
        stop = stop or Event()
        delay = interval if interval is not None else self.config.interval_seconds
        if delay <= 0:
            raise ValueError("interval must be positive")
        logger.info(
            "Monitoring started for host %s; interval=%ss", self.collector.host, delay
        )
        while not stop.is_set():
            started = time.monotonic()
            try:
                self.collect_once()
            except Exception:
                logger.exception("Collection cycle failed; continuing")
            stop.wait(max(0.0, delay - (time.monotonic() - started)))
