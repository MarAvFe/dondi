"""Rule evaluation and alert creation (architecture §5)."""

from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from . import domain
from .access import can_see
from .models import Alert, Device, DeviceGap, Point, Rule

AREA_KINDS = (Rule.ARRIVE, Rule.LEAVE, Rule.OUTSIDE)
# Alert kinds that the OwnTracks app can show as a transition (ADR-007, channel D).
INAPP_KINDS = AREA_KINDS
REMINDER_GAPS, REMINDER_WINDOW = 3, timedelta(days=7)  # DEV-03.2
# Android `status` fields (source: DeviceMetricsProvider.kt). bo, ps, hib: 0 = fine, 1 = problem.
# loc is not 0/1: 0 = always + precise, -1 = always + approximate, -2/-3 = only while open, -4 = off.
STATUS_CAUSES = {
    "bo": "la optimización de batería está activa para OwnTracks",
    "ps": "el ahorro de energía está activo",
    "hib": "Android puede pausar OwnTracks por falta de uso",
}
LOC_CAUSES = {
    -1: "OwnTracks solo tiene ubicación aproximada",
    -2: "OwnTracks no tiene permiso de ubicación todo el tiempo",
    -3: "OwnTracks no tiene permiso de ubicación todo el tiempo",
    -4: "la ubicación está desactivada para OwnTracks",
}


def status_causes(status: dict) -> list[str]:
    causes = [text for key, text in STATUS_CAUSES.items() if status.get(key) == 1]
    if status.get("loc") in LOC_CAUSES:
        causes.append(LOC_CAUSES[status["loc"]])
    return causes


def place_area(place):
    if place.polygon:
        return {"polygon": place.polygon}
    return {"center": (place.lat, place.lon), "radius_m": place.radius_m}


def in_active_hours(params: dict, when: datetime) -> bool:
    local = timezone.localtime(when)
    days = params.get("days")
    if days is not None and local.weekday() not in days:
        return False
    start, end = params.get("from"), params.get("to")
    if start and end:
        return start <= local.strftime("%H:%M") < end
    return True


def create_alert(receiver, subject, kind, text, when, rule=None, place=None):
    push = "pending" if settings.NTFY_URL and receiver.ntfy_topic else "none"
    return Alert.objects.create(
        receiver=receiver,
        subject=subject,
        rule=rule,
        kind=kind,
        text=text,
        place=place,
        occurred_at=when,
        ntfy_status=push,
    )


def on_point(point: Point):
    """Run instant rules for one new point. Late points move state but stay silent (DAT-02)."""
    if point.flags & Point.IMPLAUSIBLE:
        return
    silent = bool(point.flags & Point.LATE)
    rules = Rule.objects.filter(subject=point.subject, enabled=True).select_related("place", "receiver")
    for rule in rules:
        if rule.last_point_at and point.recorded_at <= rule.last_point_at:
            continue  # an older point never undoes a newer state
        allowed = can_see(rule.receiver, rule.subject_id, "alerts")
        event = None
        if rule.kind in AREA_KINDS and rule.place:
            dist = domain.signed_distance_m(point.lat, point.lon, **place_area(rule.place))
            obs = domain.classify(dist, point.acc)
            rule.state, rule.pending, event = domain.step(rule.state, rule.pending, obs, point.acc)
        elif rule.kind == Rule.BATTERY and point.battery is not None:
            limit = rule.subject.battery_limit_pct
            if (
                rule.state != "low"
                and point.battery < limit
                and point.battery_state not in ("charging", "full")
            ):
                rule.state, event = "low", "low"
            elif rule.state == "low" and (
                point.battery_state in ("charging", "full") or point.battery >= limit + 5
            ):
                rule.state = "ok"  # re-arm (DEV-02.2)
        rule.last_point_at = point.recorded_at
        rule.save(update_fields=["state", "pending", "last_point_at"])
        if not event or silent or not allowed:
            continue
        text = alert_text(rule, event, point)
        if text:
            create_alert(rule.receiver, rule.subject, rule.kind, text, point.recorded_at, rule, rule.place)


def alert_text(rule, event, point) -> str | None:
    name, place = rule.subject.name, rule.place.name if rule.place else ""
    if rule.kind == Rule.ARRIVE and event == "enter":
        return f"{name} llegó a {place}"
    if rule.kind == Rule.LEAVE and event == "leave":
        return f"{name} salió de {place}"
    if rule.kind == Rule.OUTSIDE and event == "leave" and in_active_hours(rule.params, point.recorded_at):
        return f"{name} salió de la zona segura {place}"
    if rule.kind == Rule.BATTERY and event == "low":
        return f"Batería baja de {name}: {point.battery} %"
    return None


def check_gaps(now=None):
    """Worker: open gaps (DEV-03.1) and send battery-saver reminders (DEV-03.2)."""
    now = now or timezone.now()
    devices = Device.objects.filter(
        revoked_at__isnull=True, last_point_at__lt=now - timedelta(seconds=domain.GAP_S)
    )
    open_gaps = DeviceGap.objects.filter(ended_at__isnull=True).values("device_id")
    for device in devices.exclude(id__in=open_gaps):
        DeviceGap.objects.create(device=device, started_at=device.last_point_at)
    for device in Device.objects.filter(revoked_at__isnull=True).select_related("subject__user"):
        recent = device.gaps.filter(started_at__gte=now - REMINDER_WINDOW).count()
        last = device.sync.get("reminder_at")
        if recent < REMINDER_GAPS or (last and datetime.fromisoformat(last) > now - REMINDER_WINDOW):
            continue
        user = device.subject.user
        if user is None:
            continue
        causes = status_causes(device.status)
        cause = "; ".join(causes) if causes else "revise que Tailscale y OwnTracks sigan activos"
        create_alert(
            user,
            device.subject,
            "gap",
            f"{device.label}: {recent} pausas sin ubicación en 7 días. Causa probable: {cause}.",
            now,
        )
        device.sync["reminder_at"] = now.isoformat()
        device.save(update_fields=["sync"])
