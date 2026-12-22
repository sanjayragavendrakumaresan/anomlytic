from datetime import datetime, timezone

from anomlytic.alerts import WebhookAlerter
from anomlytic.models import Anomaly


def test_webhook_disabled_without_url():
    alerter = WebhookAlerter("")
    event = Anomaly(
        datetime.now(timezone.utc), "host", "test", 4.0, "warning", "example", {}
    )
    assert alerter.send(event) is False
