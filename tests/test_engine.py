from datetime import datetime, timedelta, timezone

from anomlytic.config import Settings
from anomlytic.engine import MonitoringEngine
from anomlytic.models import MetricSample
from anomlytic.storage.sqlite import SQLiteStore


class FakeCollector:
    host = "fake-host"

    def collect(self):
        return MetricSample(
            datetime.now(timezone.utc), self.host,
            {"cpu_percent": 12.0, "memory_percent": 40.0, "disk_percent": 50.0},
        )


class NullAlerter:
    def send(self, anomaly):
        return False


def test_engine_collect_once_persists_sample(tmp_path):
    config = Settings(db_path=tmp_path / "engine.db", warmup_samples=5, rolling_window=10)
    engine = MonitoringEngine(config, FakeCollector(), alerter=NullAlerter())
    assert engine.collect_once() == []
    assert len(engine.store.recent_samples(1)) == 1


def test_engine_restores_recent_history_for_its_host(tmp_path):
    config = Settings(db_path=tmp_path / "warm-start.db", warmup_samples=5, rolling_window=10)
    store = SQLiteStore(config.db_path)
    now = datetime.now(timezone.utc)
    for index in range(12):
        store.add_sample(MetricSample(
            now - timedelta(seconds=12 - index), "fake-host",
            {
                "cpu_percent": 20.0 + index,
                "memory_percent": 40.0 + index / 2,
                "disk_percent": 50.0,
            },
        ))
    store.add_sample(MetricSample(
        now, "another-host",
        {"cpu_percent": 99.0, "memory_percent": 99.0, "disk_percent": 99.0},
    ))

    engine = MonitoringEngine(config, FakeCollector(), store=store, alerter=NullAlerter())

    assert len(engine.robust.history[("fake-host", "cpu_percent")]) == 10
    assert len(engine.multivariate.history["fake-host"]) == 12
    assert "another-host" not in engine.robust.history
    assert "another-host" not in engine.multivariate.history
    events = engine.collect_once()
    assert any(event["detector"] == "rolling_robust" for event in events)
    assert len(engine.robust.history[("fake-host", "cpu_percent")]) == 10
    assert len(engine.multivariate.history["fake-host"]) == 13


def test_engine_skips_invalid_persisted_samples_during_warm_start(tmp_path):
    config = Settings(db_path=tmp_path / "invalid-warm-start.db", warmup_samples=5, rolling_window=10)
    store = SQLiteStore(config.db_path)
    now = datetime.now(timezone.utc)
    store.add_sample(MetricSample(
        now - timedelta(seconds=2), "fake-host",
        {"cpu_percent": 20.0, "memory_percent": 40.0, "disk_percent": 50.0},
    ))
    store.add_sample(MetricSample(
        now - timedelta(seconds=1), "fake-host",
        {"cpu_percent": float("nan"), "memory_percent": 40.0, "disk_percent": 50.0},
    ))

    engine = MonitoringEngine(config, FakeCollector(), store=store, alerter=NullAlerter())

    assert len(engine.robust.history[("fake-host", "cpu_percent")]) == 1
    assert len(engine.multivariate.history["fake-host"]) == 1
