"""Rides from the point stream (DRV-08, DRV-04; maintainer's request 2026-12-07).

A ride starts when a subject leaves the circle of its last stop, and ends when it stays inside a new circle for
a few minutes: the same "idle breakpoint" the move-mode function uses (DRV-07.2). The ride type comes from the
average moving speed. `segment` is a pure function over points sorted by time, so the worker, the history backfill
and the tests all run the same code.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from django.db import transaction
from django.db.models import Max

from . import domain

STOP_RADIUS_M = 100  # same circle as move mode and a stay (DRV-05, DRV-07)
STOP_S = 5 * 60  # minutes inside the circle that end a ride (DRV-07.2's idle breakpoint)
GAP_S = 15 * 60  # no point for this long while moving: the phone was off, so the ride ends at its last point
MIN_FAR_M = 250  # a ride must get this far from its start: GPS drift out of the circle and back is not a ride
MIN_DISTANCE_M = 300
MOVING_KMH = 3  # slower segments are a standstill (traffic light, rest) and do not count in the moving speed
DRIVE_KMH = 21  # maintainer: "drive speed avg is 21 km/h or more"
FOOT_KMH = 12  # maintainer: walking or running averages under 12 km/h; between the two there is no default

ON_FOOT, DRIVE, UNKNOWN = "on_foot", "drive", "unknown"


@dataclass(frozen=True)
class Pt:
    t: float  # unix seconds
    lat: float
    lon: float
    speed_kmh: float | None = None


@dataclass
class Ride:
    start_i: int  # index of point A (the last point of the stop before)
    end_i: int | None  # index of point B (the first point of the stop after); None while the ride goes on
    start_t: float
    end_t: float | None
    distance_m: float = 0.0
    moving_s: float = 0.0
    moving_m: float = 0.0
    far_m: float = 0.0

    @property
    def avg_moving_kmh(self) -> float | None:
        return self.moving_m / self.moving_s * 3.6 if self.moving_s else None

    @property
    def auto_type(self) -> str:
        return classify(self.avg_moving_kmh)


def classify(avg_kmh: float | None) -> str:
    if avg_kmh is None:
        return UNKNOWN
    if avg_kmh >= DRIVE_KMH:
        return DRIVE
    if avg_kmh < FOOT_KMH:
        return ON_FOOT
    return UNKNOWN  # cycling, a slow drive or a mix: only the user knows


def _d(a: Pt, b: Pt) -> float:
    return domain.distance_m(a.lat, a.lon, b.lat, b.lon)


def _departure_t(stop: Pt, first: Pt) -> float:
    """When the subject left: a still phone reports seldom, so the last stop point can be long before departure."""
    span = first.t - stop.t
    if first.speed_kmh and first.speed_kmh >= MOVING_KMH:
        travel = _d(stop, first) / (first.speed_kmh / 3.6)
        return max(stop.t, first.t - min(travel, span))
    return stop.t


def _speed(a: Pt, b: Pt) -> float:
    return _d(a, b) / (b.t - a.t) * 3.6 if b.t > a.t else 0.0


def _add(ride: Ride, points: list[Pt], i: int) -> None:
    """Count the step from point i-1 to point i."""
    prev, p = points[i - 1], points[i]
    step = _d(prev, p)
    ride.distance_m += step
    if _speed(prev, p) >= MOVING_KMH:
        ride.moving_m += step
        ride.moving_s += p.t - prev.t
    ride.far_m = max(ride.far_m, _d(points[ride.start_i], p))


def _keep(ride: Ride) -> bool:
    return ride.far_m >= MIN_FAR_M and ride.distance_m >= MIN_DISTANCE_M


def segment(points: list[Pt]) -> list[Ride]:
    """All rides in `points` (sorted by time). The last ride has end_i None when it has not stopped yet."""
    rides: list[Ride] = []
    if not points:
        return rides
    anchor = 0  # first point of the current stop
    ride: Ride | None = None
    stop = 0  # first point of the stop the open ride may be ending in
    for i in range(1, len(points)):
        p, prev = points[i], points[i - 1]
        span = p.t - prev.t
        if ride is None:
            if _d(points[anchor], p) <= STOP_RADIUS_M:
                continue
            if span >= GAP_S:
                anchor = i  # it moved while the phone was silent: nothing to measure
                continue
            # It left inside the circle: A is the last point before the first moving step, not the last one
            # inside the circle, so the first 100 m count.
            a = i - 1
            while a > anchor and _speed(points[a - 1], points[a]) >= MOVING_KMH:
                a -= 1
            ride = Ride(start_i=a, end_i=None, start_t=_departure_t(points[a], points[a + 1]), end_t=None)
            for k in range(a + 1, i):
                _add(ride, points, k)
            stop = i
        elif span >= GAP_S:
            ride.end_i, ride.end_t = i - 1, prev.t
            if _keep(ride):
                rides.append(ride)
            ride, anchor = None, i
            continue
        _add(ride, points, i)
        if _d(points[stop], p) > STOP_RADIUS_M:
            stop = i
        elif p.t - points[stop].t >= STOP_S:
            ride.end_i, ride.end_t = stop, points[stop].t
            if _keep(ride):
                rides.append(ride)
            ride, anchor = None, stop
    if ride is not None and _keep(ride):
        rides.append(ride)
    return rides


# ---- database side ------------------------------------------------------------------------------------------


def refresh(subject) -> int:
    """Find the rides of `subject` again from the end of its last closed ride. Closed rides never change, so a
    type the user set stays; the open ride holds nothing the user set and is replaced. Returns the ride count.
    The first run for a subject reads its whole history: that is the backfill."""
    from .models import Point, Ride

    last = Ride.objects.filter(subject=subject, ended_at__isnull=False).order_by("-ended_at").first()
    rows = Point.objects.filter(subject=subject)
    if last:
        rows = rows.filter(
            recorded_at__gte=last.ended_at
        )  # its first point is B: the stop the next ride leaves
    pts = [
        Pt(at.timestamp(), lat, lon, speed)
        for at, lat, lon, speed, flags in rows.order_by("recorded_at").values_list(
            "recorded_at", "lat", "lon", "speed_kmh", "flags"
        )
        if not flags & Point.NOT_LATEST  # no hidden point and no point inside a privacy zone (PRV-02)
    ]
    found = segment(pts)
    with transaction.atomic():
        Ride.objects.filter(subject=subject, ended_at__isnull=True).delete()
        Ride.objects.bulk_create(
            Ride(
                subject=subject,
                started_at=_dt(r.start_t),
                ended_at=_dt(r.end_t) if r.end_t is not None else None,
                distance_m=round(r.distance_m),
                avg_moving_kmh=r.avg_moving_kmh,
                auto_type=r.auto_type,
            )
            for r in found
        )
    return len(found)


def _dt(t: float) -> datetime:
    return datetime.fromtimestamp(t, tz=UTC)


def refresh_changed(seen: dict) -> None:
    """Worker tick: refresh each subject that got a point since the last tick. `seen` lives in the worker."""
    from .models import Subject

    for subject in Subject.objects.annotate(last_point=Max("points__id")).select_related("user"):
        if subject.last_point and seen.get(subject.pk) != subject.last_point:
            refresh(subject)
            seen[subject.pk] = subject.last_point
