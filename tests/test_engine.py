from datetime import datetime, timezone

from anomlytic.config import Settings
from anomlytic.engine import MonitoringEngine
from anomlytic.models import MetricSample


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
