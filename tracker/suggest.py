"""Suggested places (LOC-12; maintainer's request 2026-12-07).

A place the user went to 3 times or more in the last 30 days, for 1 h or more each time, and that no saved
place covers yet. A visit is the time between two rides (DRV-08), so this reads the ride table and the points
of those stops only. Only the user's own subject is read: a share never makes suggestions from another person.
"""

from datetime import timedelta
from itertools import pairwise

from django.utils import timezone

from . import domain
from .models import Place, Point, Ride

WINDOW_DAYS = 30  # maintainer: "in 1 month"
MIN_STAY_S = 3600  # maintainer: "longer than 1h each"
MIN_VISITS = 3  # maintainer: "over 3 times"; read as 3 or more (DECISIONS.md)
SAME_PLACE_M = (
    150  # two stops this close are the same place: a stop has a 100 m circle (DRV-08), plus GPS noise
)
COVERED_M = 50  # a stop this close to a saved place belongs to it
MAX_SUGGESTIONS = 5


def _stops(subject, since, now) -> list[dict]:
    """Each period between two rides of 1 h or more, placed at the point where the ride before it ended (B).

    B is a confirmed stop: the ride ended because a later point stayed within 100 m of it (DRV-08.2). The other
    points of a long stop are no help: a still phone sends a few per day, and some are 300-900 m off
    (seen on real data), so a median of them puts home in the wrong street.
    """
    rides = list(Ride.objects.filter(subject=subject, started_at__gte=since).order_by("started_at"))
    periods = [(a.ended_at, b.started_at) for a, b in pairwise(rides) if a.ended_at]
    if rides and rides[-1].ended_at:  # still there now
        last = subject.points.order_by("-recorded_at").values_list("recorded_at", flat=True).first()
        periods.append((rides[-1].ended_at, min(last or now, now)))
    stops = []
    for start, end in periods:
        if (end - start).total_seconds() < MIN_STAY_S:
            continue
        b = next(
            (
                (lat, lon)
                for lat, lon, flags in subject.points.filter(recorded_at=start).values_list(
                    "lat", "lon", "flags"
                )
                if not flags & Point.NOT_SHOWN
            ),
            None,
        )
        if b is not None:
            stops.append({"lat": b[0], "lon": b[1], "start": start, "end": end})
    return stops


def _covered(lat: float, lon: float, places) -> bool:
    for p in places:
        area = (
            {"polygon": p.polygon} if p.polygon else {"center": (p.lat, p.lon), "radius_m": p.radius_m or 0}
        )
        if domain.signed_distance_m(lat, lon, **area) <= COVERED_M:
            return True
    return False


def suggestions(user, subject, now=None) -> list[dict]:
    now = now or timezone.now()
    since = now - timedelta(days=WINDOW_DAYS)
    groups: list[dict] = []
    for stop in _stops(subject, since, now):
        group = next(
            (
                g
                for g in groups
                if domain.distance_m(g["lat"], g["lon"], stop["lat"], stop["lon"]) <= SAME_PLACE_M
            ),
            None,
        )
        if group is None:
            group = {"lat": stop["lat"], "lon": stop["lon"], "stops": []}
            groups.append(group)
        group["stops"].append(stop)
        group["lat"] = sum(s["lat"] for s in group["stops"]) / len(group["stops"])
        group["lon"] = sum(s["lon"] for s in group["stops"]) / len(group["stops"])
    places = list(Place.objects.filter(owner=user))
    found = []
    for g in groups:
        if len(g["stops"]) < MIN_VISITS or _covered(g["lat"], g["lon"], places):
            continue
        spread = max(domain.distance_m(g["lat"], g["lon"], s["lat"], s["lon"]) for s in g["stops"])
        found.append(
            {
                "lat": round(g["lat"], 6),
                "lon": round(g["lon"], 6),
                "radius_m": int(min(max(spread + 50, 75), 200)),  # the circle the "Usar" button draws
                "visits": len(g["stops"]),
                "hours": round(sum((s["end"] - s["start"]).total_seconds() for s in g["stops"]) / 3600),
                "last": max(s["end"] for s in g["stops"]),
            }
        )
    found.sort(key=lambda f: (-f["visits"], -f["hours"]))
    return found[:MAX_SUGGESTIONS]
