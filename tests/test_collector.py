from types import SimpleNamespace

from anomlytic.collectors.host import HostCollector


def test_collector_emits_expected_local_metrics(monkeypatch):
    monkeypatch.setattr("anomlytic.collectors.host.psutil.cpu_percent", lambda interval=None: 12.5)
    monkeypatch.setattr(
        "anomlytic.collectors.host.psutil.virtual_memory",
        lambda: SimpleNamespace(percent=45.0, used=1024 * 1024 * 512),
    )
    monkeypatch.setattr(
        "anomlytic.collectors.host.psutil.disk_usage",
        lambda path: SimpleNamespace(percent=70.0),
    )
    monkeypatch.setattr(
        "anomlytic.collectors.host.psutil.net_io_counters",
        lambda: SimpleNamespace(bytes_sent=1000, bytes_recv=2000),
    )

    sample = HostCollector(disk_path="/").collect()

    assert sample.host
    assert sample.metrics["cpu_percent"] == 12.5
    assert sample.metrics["memory_percent"] == 45.0
    assert sample.metrics["disk_percent"] == 70.0
    assert sample.metrics["network_sent_kbps"] == 0.0
    assert sample.metrics["network_recv_kbps"] == 0.0
