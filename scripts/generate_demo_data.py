"""Generate deterministic labelled multivariate time-series demo data."""
from __future__ import annotations

import csv
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path


def generate_demo_data(output: Path, rows: int = 720, seed: int = 17) -> Path:
    random.seed(seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    start = datetime.now(timezone.utc) - timedelta(minutes=rows)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "timestamp", "cpu_percent", "memory_percent", "disk_percent", "label"
        ])
        for index in range(rows):
            cpu = 32 + 7 * math.sin(index / 18) + random.gauss(0, 1.8)
            memory = 48 + 4 * math.sin(index / 45) + random.gauss(0, 1.0)
            disk = 55 + index * 0.008 + random.gauss(0, 0.15)
            label = "normal"
            if 240 <= index < 248:
                cpu += 48
                label = "spike"
            if 420 <= index < 455:
                memory += (index - 419) * 0.7
                label = "gradual_drift"
            if 570 <= index < 585:
                cpu += 12
                memory -= 10
                label = "multivariate_shift"
            writer.writerow([
                (start + timedelta(minutes=index)).isoformat(),
                round(cpu, 2), round(memory, 2), round(disk, 2), label,
            ])
    return output


def main() -> None:
    result = generate_demo_data(Path("data/demo_metrics.csv"))
    print(f"Wrote {result}")


if __name__ == "__main__":
    main()
