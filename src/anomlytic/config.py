"""Environment-backed application configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    db_path: Path = Path(os.getenv("ANOMLYTIC_DB_PATH", "./anomlytic.db"))
    api_host: str = os.getenv("ANOMLYTIC_API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("ANOMLYTIC_API_PORT", "8000"))
    interval_seconds: float = float(os.getenv("ANOMLYTIC_INTERVAL_SECONDS", "5"))
    warmup_samples: int = int(os.getenv("ANOMLYTIC_WARMUP_SAMPLES", "30"))
    rolling_window: int = int(os.getenv("ANOMLYTIC_ROLLING_WINDOW", "60"))
    z_threshold: float = float(os.getenv("ANOMLYTIC_Z_THRESHOLD", "3.5"))
    webhook_url: str = os.getenv("ANOMLYTIC_WEBHOOK_URL", "").strip()

    def validate(self) -> Settings:
        if self.interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive")
        if self.warmup_samples < 5:
            raise ValueError("warmup_samples must be at least 5")
        if self.rolling_window < self.warmup_samples:
            raise ValueError("rolling_window must be >= warmup_samples")
        if self.z_threshold <= 0:
            raise ValueError("z_threshold must be positive")
        if not 1 <= self.api_port <= 65535:
            raise ValueError("api_port must be between 1 and 65535")
        return self


settings = Settings().validate()
