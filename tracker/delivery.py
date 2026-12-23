"""Push delivery to a self-hosted ntfy (ADR-007). The only module that makes outbound HTTP (CONSTRAINTS C-3)."""

import logging
import urllib.error
import urllib.request

from django.conf import settings

from .models import Alert

log = logging.getLogger(__name__)
MAX_TRIES = 5


def send_pending():
    if not settings.NTFY_URL:
        return 0
    sent = 0
    for alert in Alert.objects.filter(ntfy_status="pending").select_related("receiver")[:50]:
        sent += send_one(alert)
    return sent


def send_one(alert: Alert) -> int:
    url = f"{settings.NTFY_URL}/{alert.receiver.ntfy_topic}"
    if not url.startswith(("http://", "https://")):
        alert.ntfy_status, alert.ntfy_error = "failed", "NTFY_URL needs http(s)://"
        alert.save(update_fields=["ntfy_status", "ntfy_error"])
        return 0
    headers = {"Title": settings.APP_NAME, "Tags": "round_pushpin"}
    if settings.NTFY_TOKEN:
        headers["Authorization"] = f"Bearer {settings.NTFY_TOKEN}"
    request = urllib.request.Request(url, data=alert.text.encode(), headers=headers, method="POST")  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=10):  # noqa: S310 - host comes from the admin's setting
            alert.ntfy_status = "sent"
    except (urllib.error.URLError, OSError) as exc:
        alert.ntfy_tries += 1
        alert.ntfy_error = str(exc)[:200]
        alert.ntfy_status = "failed" if alert.ntfy_tries >= MAX_TRIES else "pending"
        log.warning("ntfy delivery failed for alert %s: %s", alert.pk, exc)
    alert.save(update_fields=["ntfy_status", "ntfy_tries", "ntfy_error"])
    return int(alert.ntfy_status == "sent")
