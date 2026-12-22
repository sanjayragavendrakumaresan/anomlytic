"""Optional webhook alert delivery with bounded network timeouts."""
from __future__ import annotations

import json
import logging
from urllib.error import URLError
from urllib.request import Request, urlopen

from anomlytic.models import Anomaly

logger = logging.getLogger(__name__)


class WebhookAlerter:
    """POST anomaly events to a configured webhook; disabled when URL is empty."""

    def __init__(self, url: str = "", timeout: float = 3.0) -> None:
        self.url, self.timeout = url.strip(), timeout

    def send(self, anomaly: Anomaly) -> bool:
        if not self.url:
            return False
        payload = json.dumps(anomaly.to_dict()).encode("utf-8")
        request = Request(
            self.url, data=payload,
            headers={"Content-Type": "application/json", "User-Agent": "Anomlytic/0.1"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return 200 <= response.status < 300
        except (URLError, TimeoutError, OSError) as exc:
            logger.warning("Webhook delivery failed: %s", exc)
            return False
