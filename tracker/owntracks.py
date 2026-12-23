"""OwnTracks HTTP receive and response (docs/contracts/owntracks-http.md; protocol facts: research §3)."""

import hashlib
import json
import logging
import math
import time
from datetime import UTC, datetime, timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from . import domain, modes, privacy, rules
from .access import log_read, visible_subjects
from .models import Alert, Device, IngestReject, PendingCommand, Place, Point, Rule, TransitionEvent

log = logging.getLogger(__name__)
MIN_TST = 1230768000  # 2009-01-01: older stamps are clock errors
CARDS_EVERY = timedelta(hours=24)
STATUS_EVERY = timedelta(hours=24)  # DEV-03.3
INAPP_MAX_AGE = timedelta(hours=1)  # an in-app alert older than this is stale news


# The app sends these too; the contract table says to ignore them.
IGNORED_TYPES = {"lwt", "card", "cmd", "steps", "beacon", "configuration", "request"}


class Reject(ValueError):
    pass


def _epoch(value) -> datetime:
    if not isinstance(value, int | float) or isinstance(value, bool) or not math.isfinite(value):
        raise Reject("timestamp is not a number")
    if value < MIN_TST or value > time.time() + 600:
        raise Reject("timestamp out of range")
    return datetime.fromtimestamp(value, tz=UTC)


def _num(msg, key, kind=int):
    value = msg.get(key)
    if value is None or isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return kind(value) if math.isfinite(value) else None


def _coords(msg):
    lat, lon = _num(msg, "lat", float), _num(msg, "lon", float)
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise Reject("bad lat/lon")
    return lat, lon


def handle(device: Device, body: bytes) -> list:
    """Process one POST body; return the response array. Raises nothing for bad messages (F7)."""
    if not body.strip():
        return []  # the app posts an empty body when a user is deleted in the app
    try:
        msg = json.loads(body)
        if not isinstance(msg, dict):
            raise Reject("body is not an object")
        kind = msg.get("_type")
        if kind == "location":
            store_location(device, msg)
        elif kind == "transition":
            store_transition(device, msg)
        elif kind in ("waypoint", "waypoints"):
            store_waypoints(device, msg)
        elif kind == "status":
            device.status = msg.get("android") if isinstance(msg.get("android"), dict) else {}
            device.status_at = timezone.now()
            device.save(update_fields=["status", "status_at"])
        elif kind == "encrypted":
            raise Reject("payload encryption is not configured")  # ADR-003: a later setup option
        elif kind not in IGNORED_TYPES:
            raise Reject(f"unknown _type {str(kind)[:40]!r}")
    except (Reject, json.JSONDecodeError, UnicodeDecodeError) as exc:
        IngestReject.objects.create(device=device, reason=str(exc)[:200], body=_reject_body(device, body))
        log.info("rejected message from device %s: %s", device.pk, exc)
    return build_response(device)


def _reject_body(device: Device, body: bytes) -> str:
    """The stored copy of a bad message. A location inside a privacy zone is not kept, even here (PRV-01.2)."""
    text = body[:4096].decode(errors="replace")
    try:
        msg = json.loads(body)
        lat, lon = float(msg["lat"]), float(msg["lon"])
        if domain.zone_containing(lat, lon, _num(msg, "acc"), privacy_areas(device.subject)):
            return "[removed: inside a privacy zone]"
    except (ValueError, TypeError, KeyError, Reject, AttributeError):
        pass
    return text


def store_location(device: Device, msg: dict):
    lat, lon = _coords(msg)
    recorded = _epoch(msg.get("tst"))
    now = timezone.now()
    subject = device.subject
    acc = _num(msg, "acc")
    areas = privacy_areas(subject)
    if areas or device.in_privacy_zone:
        zone = domain.zone_containing(lat, lon, acc, areas)
        if zone is not None:
            return _inside_privacy_zone(device, areas, zone, recorded)
        if device.in_privacy_zone:
            _leave_privacy_zone(device, areas, lat, lon, recorded)
    flags = 0
    if acc is not None and acc > domain.ROUTE_MAX_ACC_M:
        flags |= Point.LOW_ACCURACY
    if (now - recorded).total_seconds() > domain.LATE_S:
        flags |= Point.LATE
    prev = (
        Point.objects.filter(subject=subject, recorded_at__lt=recorded)
        .annotate(bad=F("flags").bitand(Point.IMPLAUSIBLE))  # hidden points still count for jump checks
        .filter(bad=0)
        .order_by("-recorded_at")
        .values_list("lat", "lon", "recorded_at")
        .first()
    )
    if domain.implausible(prev and (prev[0], prev[1], prev[2].timestamp()), (lat, lon, recorded.timestamp())):
        flags |= Point.IMPLAUSIBLE
    try:
        device_created = _epoch(msg["created_at"]) if "created_at" in msg else None
    except Reject:
        device_created = None  # optional field; a bad value must not lose the point
    bs = _num(msg, "bs")
    vel = _num(msg, "vel", float)
    extra = {k: v for k, v in msg.items() if k not in KNOWN_LOCATION_KEYS}
    with transaction.atomic():
        point, new = Point.objects.get_or_create(
            device=device,
            recorded_at=recorded,
            defaults=dict(
                subject=subject,
                device_created_at=device_created,
                lat=lat,
                lon=lon,
                acc=acc,
                alt=_num(msg, "alt"),
                vac=_num(msg, "vac"),
                speed_kmh=vel,
                course=_num(msg, "cog"),
                battery=_num(msg, "batt"),
                battery_state=Point.BATTERY_STATES.get(bs, "") if bs is not None else "",
                conn=str(msg.get("conn") or "")[:1],
                trigger=str(msg.get("t") or "")[:4],
                monitoring=_num(msg, "m"),
                provider=str(msg.get("source") or "")[:20],
                in_regions=msg.get("inregions") if isinstance(msg.get("inregions"), list) else None,
                flags=flags,
                extra=extra or None,
            ),
        )
        if not new:
            return  # DAT-01: a repeated message adds nothing
        if point.usable or not subject.latest_point_id:
            latest = subject.latest_point
            if latest is None or not latest.usable or latest.recorded_at < recorded:
                subject.latest_point = point
                subject.save(update_fields=["latest_point"])
        if device.last_point_at is None or device.last_point_at < recorded:
            device.last_point_at = recorded
            device.save(update_fields=["last_point_at"])
        device.gaps.filter(ended_at__isnull=True).update(ended_at=recorded)
        rules.on_point(point)
        modes.after_point(device, point)


def privacy_areas(subject) -> list[dict]:
    """Areas of the privacy zones of the subject's owner (PRV-01.1)."""
    return privacy.areas_of(subject.owner_id)


def _store_edge_point(device: Device, edge: tuple[float, float], recorded: datetime):
    """One point on a zone border (PRV-01.3, PRV-01.4). It has no accuracy, speed or battery: it is not a reading."""
    subject = device.subject
    point, new = Point.objects.get_or_create(
        device=device,
        recorded_at=recorded,
        defaults=dict(subject=subject, lat=edge[0], lon=edge[1], flags=Point.PRIVACY_EDGE),
    )
    if not new:
        return
    latest = subject.latest_point
    if latest is None or not latest.usable or latest.recorded_at < recorded:
        subject.latest_point = point
        subject.save(update_fields=["latest_point"])
    rules.on_point(point)


def _inside_privacy_zone(device: Device, areas: list[dict], zone: dict, recorded: datetime):
    """PRV-01.2: nothing from this message is stored. The phone still counts as alive (PRV-01.8)."""
    with transaction.atomic():
        if not device.in_privacy_zone:
            ref = (
                Point.objects.filter(subject=device.subject, recorded_at__lt=recorded)
                .annotate(bad=F("flags").bitand(Point.NOT_SHOWN))
                .filter(bad=0)
                .order_by("-recorded_at")
                .first()
            )
            edge = domain.privacy_edge(ref.lat, ref.lon, areas, start=zone) if ref else None
            if edge:
                _store_edge_point(device, edge, recorded)
            device.in_privacy_zone = True
        if device.last_point_at is None or device.last_point_at < recorded:
            device.last_point_at = recorded
        device.save(update_fields=["in_privacy_zone", "last_point_at"])
        device.gaps.filter(ended_at__isnull=True).update(ended_at=recorded)


def _leave_privacy_zone(device: Device, areas: list[dict], lat: float, lon: float, recorded: datetime):
    """The first point outside after a stay inside: a border point one second before it (PRV-01.4)."""
    with transaction.atomic():
        edge = domain.privacy_edge(lat, lon, areas) if areas else None  # no zones left: nothing to show
        if edge:
            _store_edge_point(device, edge, recorded - timedelta(seconds=1))
        device.in_privacy_zone = False
        device.save(update_fields=["in_privacy_zone"])


# Fields mapped to columns; SSID and BSSID are listed so they are dropped, not kept in `extra` (P-3, C-5).
KNOWN_LOCATION_KEYS = {
    "_type", "_id", "lat", "lon", "tst", "created_at", "acc", "alt", "vac", "vel", "cog", "batt", "bs", "conn",
    "t", "m", "source", "inregions", "inrids", "tid", "topic", "SSID", "BSSID",
}  # fmt: skip


def store_transition(device: Device, msg: dict):
    wtst = msg.get("wtst")
    place = Place.objects.filter(ot_tst=wtst).first() if isinstance(wtst, int) else None
    lat, lon = (msg.get("lat"), msg.get("lon")) if "lat" in msg else (None, None)
    if isinstance(lat, int | float) and isinstance(lon, int | float):
        areas = privacy_areas(device.subject)  # PRV-01.7
        if areas and domain.zone_containing(lat, lon, _num(msg, "acc"), areas):
            lat = lon = None
    TransitionEvent.objects.create(
        device=device,
        subject=device.subject,
        recorded_at=_epoch(msg.get("tst")),
        event=str(msg.get("event", ""))[:5],
        place=place,
        desc=str(msg.get("desc", ""))[:120],
        lat=lat if isinstance(lat, int | float) else None,
        lon=lon if isinstance(lon, int | float) else None,
        acc=_num(msg, "acc"),
        trigger=str(msg.get("t", ""))[:2],
    )


def store_waypoints(device: Device, msg: dict):
    """Regions made on the phone become places that wait for the owner's approval (contract)."""
    items = msg.get("waypoints", []) if msg.get("_type") == "waypoints" else [msg]
    owner = device.subject.owner
    for wp in items if isinstance(items, list) else []:
        if not isinstance(wp, dict) or not isinstance(wp.get("tst"), int):
            continue
        if Place.objects.filter(ot_tst=wp["tst"]).exists():
            continue  # one of ours, pushed earlier
        try:
            lat, lon = _coords(wp)
        except Reject:
            continue
        radius = _num(wp, "rad") or 100
        Place.objects.create(
            owner=owner,
            name=str(wp.get("desc") or "Lugar del teléfono")[:80],
            lat=lat,
            lon=lon,
            radius_m=max(radius, 20),
            ot_tst=wp["tst"],
            source=Place.PHONE,
            approved=False,
        )


# ---- response -------------------------------------------------------------------------------------------


def _key(items) -> str:
    return hashlib.sha256(json.dumps(items, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _ts(dt: datetime) -> int:
    return int(dt.timestamp())


def device_places(device: Device):
    """Places of the phone's user, plus places in enabled rules that watch this phone's subject (DECISIONS)."""
    ruled = Rule.objects.filter(subject=device.subject, enabled=True, place__isnull=False).values("place_id")
    return (
        Place.objects.filter(approved=True)
        .exclude(kind=Place.PRIVACY)  # PRV-01.6
        .filter(Q(owner_id=device.subject.owner_id) | Q(id__in=ruled))
        .order_by("id")
    )


def waypoint(place: Place) -> dict:
    if place.polygon:
        center = domain.polygon_center(place.polygon)
        radius = domain.bounding_radius_m(center, place.polygon)
    else:
        center, radius = (place.lat, place.lon), place.radius_m
    return {
        "_type": "waypoint",
        "desc": place.name,
        "lat": center[0],
        "lon": center[1],
        "rad": radius,
        "tst": place.ot_tst,
    }


def build_response(device: Device) -> list:
    now = timezone.now()
    user = device.subject.user or device.subject.owner
    out: list[dict] = []
    sync = dict(device.sync)

    # Users the phone may show (LOC-01.4): live share only, latest point only.
    others = list(
        visible_subjects(user, "live")
        .exclude(pk=device.subject_id)
        .select_related("latest_point", "user")
        .prefetch_related("devices")
        .order_by("id")
    )
    cards_key = _key([(s.id, s.tid, s.name) for s in others])
    cards_at = sync.get("cards_at")
    if (
        sync.get("cards_key") != cards_key
        or not cards_at
        or datetime.fromisoformat(cards_at) < now - CARDS_EVERY
    ):
        out += [{"_type": "card", "tid": s.tid, "name": s.name} for s in others]
        sync["cards_key"], sync["cards_at"] = cards_key, now.isoformat()
    shown = []
    for s in others:
        p = s.latest_point
        if p is None:
            continue
        msg = {"_type": "location", "tid": s.tid, "lat": p.lat, "lon": p.lon, "tst": _ts(p.recorded_at)}
        msg.update(
            {k: v for k, v in (("acc", p.acc), ("batt", p.battery), ("cog", p.course)) if v is not None}
        )
        if p.speed_kmh is not None:
            msg["vel"] = int(p.speed_kmh)
        owner_name = s.user.username if s.user else f"thing{s.id}"
        msg["topic"] = f"owntracks/{owner_name}/{s.tid.lower()}"
        out.append(msg)
        shown.append(s)
    log_read(shown, "live", reader=user)

    # In-app alerts as transitions (ADR-007). Place coordinates, not the point: the alert may not imply a live share.
    alerts = Alert.objects.filter(
        receiver=user,
        inapp_sent_at__isnull=True,
        kind__in=rules.INAPP_KINDS,
        created_at__gte=now - INAPP_MAX_AGE,
    ).select_related("subject", "place")
    for a in alerts:
        if a.place is None:
            continue
        out.append(
            {
                "_type": "transition",
                "tid": a.subject.tid,
                "event": "enter" if a.kind == Rule.ARRIVE else "leave",
                "desc": a.place.name,
                "tst": _ts(a.occurred_at),
                "wtst": a.place.ot_tst,
                "lat": a.place.lat,
                "lon": a.place.lon,
                "acc": 0,
                "t": "c",
            }
        )
    alerts.update(inapp_sent_at=now)

    # Phone regions (LOC-05.4): clear then set, so places deleted on the server leave the phone too.
    places = [waypoint(p) for p in device_places(device)]
    places_key = _key(places)
    if sync.get("places_key") != places_key:
        out.append({"_type": "cmd", "action": "clearWaypoints"})
        out.append(
            {
                "_type": "cmd",
                "action": "setWaypoints",
                "waypoints": {"_type": "waypoints", "waypoints": places},
            }
        )
        sync["places_key"] = places_key

    for cmd in device.commands.filter(sent_at__isnull=True).order_by("id"):
        out.append({"_type": "cmd", "action": cmd.action, **cmd.payload})
        cmd.sent_at = now
        cmd.save(update_fields=["sent_at"])

    asked = sync.get("status_at")
    if not asked or datetime.fromisoformat(asked) < now - STATUS_EVERY:
        out.append({"_type": "cmd", "action": "status"})
        sync["status_at"] = now.isoformat()

    if sync != device.sync:
        device.sync = sync
        device.save(update_fields=["sync"])
    return out


def request_location(subject):
    """COM-02.2: the next POST of each phone of the subject carries `reportLocation`."""
    for device in subject.devices.filter(revoked_at__isnull=True):
        PendingCommand.objects.get_or_create(device=device, action="reportLocation", sent_at=None)
