"""Automatic move mode during a ride (DRV-07, maintainer's choice Q14 option A, 2026-12-05).

The phone reports its mode in every location (`m`: -1 quiet, 0 manual, 1 significant, 2 move). When a phone in
significant mode moves fast, the next response asks for move mode (a point each 10 s); when a phone in move mode
stands still for a few minutes, the next response asks for significant mode again. The phone obeys only with
"Remote configuration" on, and only the `monitoring` key is ever sent (source: Preferences.importConfiguration).
"""

from datetime import datetime, timedelta

from django.conf import settings

from . import domain
from .models import PendingCommand, Point

SIGNIFICANT, MOVE = 1, 2
MOVING_KMH = 20  # faster than walking or jogging: a ride, not a stroll
STOP_S = 5 * 60  # "a few minutes stopped" closes the ride for the phone
STOP_RADIUS_M = 100  # same radius as a stay (DRV-05)
RESEND_S = 120  # the phone may not have answered yet; do not repeat the same request sooner
MIN_SPAN_S = 30  # a speed from two points closer in time than this is GPS noise
# DRV-07.6. The phone asks Android for a point each `moveModeLocatorInterval` s (default 10) but accepts them up
# to 1 s apart unless `pegLocatorFastestIntervalToInterval` is on (default off): that is the 1 point per second
# seen on a real phone. Source: owntracks/android BackgroundService.kt and DefaultsProvider.kt at 4d33822b.
MOVE_INTERVALS = (5, 10, 30, 60)
PHONE_DEFAULT_MOVE_S = 10


def _speed_kmh(prev: Point, point: Point) -> float | None:
    span = (point.recorded_at - prev.recorded_at).total_seconds()
    if span < MIN_SPAN_S:
        return None
    return domain.distance_m(prev.lat, prev.lon, point.lat, point.lon) / span * 3.6


def wanted_mode(device, point: Point) -> int | None:
    """The mode the phone should be in, or None to leave it alone."""
    if point.monitoring not in (SIGNIFICANT, MOVE) or not point.usable or point.flags & Point.LATE:
        return None  # quiet and manual are the user's own choice (DRV-07.3)
    earlier = Point.objects.filter(device=device, recorded_at__lt=point.recorded_at).order_by("-recorded_at")
    if point.monitoring == SIGNIFICANT:
        if point.speed_kmh is not None and point.speed_kmh >= MOVING_KMH:
            return MOVE
        prev = next((p for p in earlier[:5] if p.usable), None)
        speed = prev and _speed_kmh(prev, point)
        return MOVE if speed and speed >= MOVING_KMH else None
    window = point.recorded_at - timedelta(seconds=STOP_S)
    recent = [p for p in earlier.filter(recorded_at__gte=window) if p.usable]
    covered = earlier.filter(recorded_at__lt=window).exists()  # we know where it was for the whole window
    if covered and all(
        domain.distance_m(p.lat, p.lon, point.lat, point.lon) <= STOP_RADIUS_M for p in recent
    ):
        return SIGNIFICANT
    return None


def after_point(device, point: Point):
    """Queue a `setConfiguration` with only `monitoring` when the phone should change mode (DRV-07)."""
    if not settings.AUTO_MOVE_MODE or not device.auto_move:
        return
    want = wanted_mode(device, point)
    if want is None or want == point.monitoring:
        return
    last = device.sync.get("mode_request") or {}
    if last.get("want") == want and datetime.fromisoformat(last["at"]) > point.received_at - timedelta(
        seconds=RESEND_S
    ):
        return
    _queue_mode(device, want)
    device.sync["mode_request"] = {"want": want, "at": point.received_at.isoformat()}
    device.save(update_fields=["sync"])


def _queue_mode(device, want: int):
    """One unsent mode request at most; an unsent interval request (DRV-07.6) stays."""
    for cmd in PendingCommand.objects.filter(device=device, action="setConfiguration", sent_at__isnull=True):
        if set(cmd.payload.get("configuration", {})) == {"_type", "monitoring"}:
            cmd.delete()
    PendingCommand.objects.create(
        device=device,
        action="setConfiguration",
        payload={"configuration": {"_type": "configuration", "monitoring": want}},
    )


def change_settings(device, auto_move: bool, interval_s: int | None):
    """DRV-07.5, DRV-07.6: the owner's switch and interval. Each change goes out with the next response."""
    if interval_s != device.move_interval_s:
        for cmd in PendingCommand.objects.filter(
            device=device, action="setConfiguration", sent_at__isnull=True
        ):
            if "moveModeLocatorInterval" in cmd.payload.get("configuration", {}):
                cmd.delete()
        PendingCommand.objects.create(
            device=device,
            action="setConfiguration",
            payload={
                "configuration": {
                    "_type": "configuration",
                    "moveModeLocatorInterval": interval_s or PHONE_DEFAULT_MOVE_S,
                    "pegLocatorFastestIntervalToInterval": interval_s is not None,
                }
            },
        )
    if device.auto_move and not auto_move:
        last = Point.objects.filter(device=device).order_by("-recorded_at").first()
        if last and last.monitoring == MOVE:  # stop the battery drain now, not at the next stop
            _queue_mode(device, SIGNIFICANT)
    device.auto_move, device.move_interval_s = auto_move, interval_s
    device.save(update_fields=["auto_move", "move_interval_s"])
