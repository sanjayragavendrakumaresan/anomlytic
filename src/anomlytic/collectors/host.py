"""Collect host CPU, memory, disk and network throughput using psutil."""
from __future__ import annotations

import platform
import socket
import time
from datetime import datetime, timezone

import psutil

from anomlytic.models import MetricSample


class HostCollector:
    """Collect local host metrics; no telemetry leaves the machine."""

    def __init__(self, disk_path: str | None = None) -> None:
        self.host = socket.gethostname()
        self.disk_path = disk_path or ("C:\\" if platform.system() == "Windows" else "/")
        self._last_net = None
        self._last_net_time = None
        psutil.cpu_percent(interval=None)

    def collect(self) -> MetricSample:
        now = time.monotonic()
        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(self.disk_path)
        net = psutil.net_io_counters()
        sent_rate = recv_rate = 0.0
        if self._last_net is not None and self._last_net_time is not None:
            elapsed = max(now - self._last_net_time, 1e-6)
            sent_rate = max(0, net.bytes_sent - self._last_net.bytes_sent) / elapsed / 1024
            recv_rate = max(0, net.bytes_recv - self._last_net.bytes_recv) / elapsed / 1024
        self._last_net, self._last_net_time = net, now
        metrics = {
            "cpu_percent": float(cpu),
            "memory_percent": float(memory.percent),
            "memory_used_mb": float(memory.used / (1024 * 1024)),
            "disk_percent": float(disk.percent),
            "network_sent_kbps": float(sent_rate),
            "network_recv_kbps": float(recv_rate),
        }
        return MetricSample(datetime.now(timezone.utc), self.host, metrics)
