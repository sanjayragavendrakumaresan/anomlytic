from datetime import datetime, timezone

from anomlytic.models import Anomaly, MetricSample
from anomlytic.storage.sqlite import SQLiteStore


def test_store_round_trips_sample_and_anomaly(tmp_path):
    store = SQLiteStore(tmp_path / "test.db")
    sample = MetricSample(
        datetime.now(timezone.utc), "host",
        {"cpu_percent": 25.0, "memory_percent": 40.0, "disk_percent": 50.0},
    )
    store.add_sample(sample)
    assert store.recent_samples(1)[0]["cpu_percent"] == 25.0
    anomaly = Anomaly(
        sample.timestamp, "host", "test", 5.0, "warning", "spike",
        {"cpu_percent": {"observed": 99}},
    )
    store.add_anomaly(anomaly)
    saved = store.recent_anomalies(1)[0]
    assert saved["summary"] == "spike"
    assert saved["evidence"]["cpu_percent"]["observed"] == 99
    assert store.hosts() == ["host"]


def test_store_host_filter_and_limits(tmp_path):
    store = SQLiteStore(tmp_path / "test.db")
    for host in ("a", "b"):
        store.add_sample(MetricSample(
            datetime.now(timezone.utc), host,
            {"cpu_percent": 1, "memory_percent": 2, "disk_percent": 3},
        ))
    assert len(store.recent_samples(host="a")) == 1
    assert len(store.recent_samples(limit=0)) == 1
