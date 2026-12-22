from datetime import datetime, timedelta, timezone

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


def test_prune_before_removes_old_records_and_preserves_recent_records(tmp_path):
    store = SQLiteStore(tmp_path / "retention.db")
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=45)
    recent = now - timedelta(days=2)

    for timestamp, host in ((old, "old-host"), (recent, "recent-host")):
        store.add_sample(MetricSample(
            timestamp, host, {"cpu_percent": 10, "memory_percent": 20, "disk_percent": 30},
        ))
        store.add_anomaly(Anomaly(
            timestamp, host, "test", 4.0, "warning", "test event",
        ))

    preview = store.prune_before(now - timedelta(days=30), dry_run=True)
    assert preview == {"samples": 1, "anomalies": 1}
    assert len(store.recent_samples(limit=10)) == 2
    assert len(store.recent_anomalies(limit=10)) == 2

    deleted = store.prune_before(now - timedelta(days=30))
    assert deleted == {"samples": 1, "anomalies": 1}
    assert [sample["host"] for sample in store.recent_samples(limit=10)] == ["recent-host"]
    assert [event["host"] for event in store.recent_anomalies(limit=10)] == ["recent-host"]
