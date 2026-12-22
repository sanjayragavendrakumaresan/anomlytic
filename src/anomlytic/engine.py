"""Coordinates collection, validation, detection, alerting and persistence."""
from __future__ import annotations

import logging
import time
from datetime import datetime
from threading import Event

from anomlytic.alerts import WebhookAlerter
from anomlytic.collectors.host import HostCollector
from anomlytic.config import Settings, settings
from anomlytic.detectors.multivariate import MultivariateDetector
from anomlytic.detectors.robust import RollingRobustDetector
from anomlytic.models import MetricSample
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
        self._restore_detector_history()

    def _restore_detector_history(self) -> int:
        """Seed detector windows from valid persisted samples for this host."""
        limit = max(self.robust.window, self.multivariate.window)
        try:
            rows = self.store.recent_samples(limit=limit, host=self.collector.host)
        except (ValueError, TypeError, OSError) as exc:
            logger.warning("Could not restore detector history from storage: %s", exc)
            return 0

        samples: list[MetricSample] = []
        for row in rows:
            try:
                sample = MetricSample(
                    timestamp=datetime.fromisoformat(row["timestamp"]),
                    host=row["host"],
                    metrics={
                        key: float(value)
                        for key, value in row.items()
                        if key not in {"timestamp", "host"}
                    },
                )
                validate_sample(sample)
            except (KeyError, TypeError, ValueError) as exc:
                logger.warning("Skipping invalid persisted sample during warm start: %s", exc)
                continue
            samples.append(sample)

        self.robust.warm_start(samples)
        self.multivariate.warm_start(samples)
        if samples:
            logger.info(
                "Restored detector history for host %s from %d valid persisted samples",
                self.collector.host, len(samples),
            )
        return len(samples)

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
