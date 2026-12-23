"""Pure location logic. No Django imports, so it is fast to test (architecture §2)."""

from __future__ import annotations

import math

EARTH_M = 6_371_000.0

# Numbers with their reasons (docs/DECISIONS.md "Numbers").
LATE_S = 10 * 60  # DAT-02: older points update state but never alert
GAP_S = 45 * 60  # DEV-03.1: 3 missed 15-min Android pings
IMPLAUSIBLE_KMH = 300  # DAT-03.1
ROUTE_MAX_ACC_M = 100  # LOC-03.2: worse points stay out of routes
RULE_MAX_ACC_M = 200  # a point this vague can't say which side of a border it is on
ENTER_SURE_ACC_M = 50  # one point this precise is enough to arrive
LEAVE_BUFFER_M = 30  # leaving needs this margin past the border (LOC-05.2)
PRIVACY_ZONE_MAX_M = (
    400  # PRV-01.10: a bigger zone would hide where the person goes, not only where they live
)
PRIVACY_MARGIN_MAX_M = 100  # PRV-01.5: a vague point near a zone may be inside; hide it, up to this far


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_M * math.asin(math.sqrt(a))


def _local_xy(lat0: float, lon0: float, lat: float, lon: float) -> tuple[float, float]:
    # Equirectangular projection around the point: exact enough for areas of a few km.
    return (
        math.radians(lon - lon0) * EARTH_M * math.cos(math.radians(lat0)),
        math.radians(lat - lat0) * EARTH_M,
    )


def _segment_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def signed_distance_m(lat: float, lon: float, *, center=None, radius_m=None, polygon=None) -> float:
    """Distance from the point to the area border: negative inside, positive outside."""
    if polygon:
        pts = [_local_xy(lat, lon, a, b) for a, b in polygon]
        inside = False
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1], strict=True):
            if (ay > 0) != (by > 0) and ax + (0 - ay) * (bx - ax) / (by - ay) > 0:
                inside = not inside
        edge = min(
            _segment_distance(0, 0, ax, ay, bx, by)
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1], strict=True)
        )
        return -edge if inside else edge
    return distance_m(lat, lon, *center) - radius_m


def classify(dist_m: float, acc_m: int | None) -> str | None:
    """'in', 'out', or None when the point can't decide (too vague, or near the border on the outside)."""
    acc = acc_m or 0
    if acc > RULE_MAX_ACC_M:
        return None
    if dist_m <= 0:
        return "in"
    if dist_m > max(LEAVE_BUFFER_M, acc):
        return "out"
    return None


def step(state: str, pending: int, obs: str | None, acc_m: int | None) -> tuple[str, int, str | None]:
    """Hysteresis for one rule (architecture §5). Returns (state, pending, event 'enter'|'leave'|None).

    The first observation sets the state without an event, so a new rule never alerts on the present.
    """
    if obs is None:
        return state, pending, None
    if state == "unknown":
        return ("inside" if obs == "in" else "outside"), 0, None
    if state == "outside" and obs == "in":
        if (acc_m is not None and acc_m <= ENTER_SURE_ACC_M) or pending >= 1:
            return "inside", 0, "enter"
        return state, pending + 1, None
    if state == "inside" and obs == "out":
        if pending >= 1:
            return "outside", 0, "leave"
        return state, pending + 1, None
    return state, 0, None  # an observation that agrees with the state resets the count


def implausible(prev: tuple[float, float, float] | None, cur: tuple[float, float, float]) -> bool:
    """(lat, lon, epoch_s) of the previous accepted point and this one. DAT-03.1."""
    if prev is None:
        return False
    dist = distance_m(prev[0], prev[1], cur[0], cur[1])
    dt = abs(cur[2] - prev[2])
    if dist < 1000:  # GPS jitter over short distances is not a teleport
        return False
    return dt == 0 or dist / dt * 3.6 > IMPLAUSIBLE_KMH


def polygon_center(polygon: list[list[float]]) -> tuple[float, float]:
    return sum(p[0] for p in polygon) / len(polygon), sum(p[1] for p in polygon) / len(polygon)


def bounding_radius_m(center: tuple[float, float], polygon: list[list[float]]) -> int:
    """OwnTracks regions are circles: a polygon goes to phones as the circle that holds it."""
    return math.ceil(max(distance_m(*center, p[0], p[1]) for p in polygon))


# ---- privacy zones (PRV-01) -----------------------------------------------------------------------------


def _from_xy(lat0: float, lon0: float, x: float, y: float) -> tuple[float, float]:
    return (
        lat0 + math.degrees(y / EARTH_M),
        lon0 + math.degrees(x / (EARTH_M * math.cos(math.radians(lat0)))),
    )


def border_point(lat: float, lon: float, *, center=None, radius_m=None, polygon=None) -> tuple[float, float]:
    """The point on the area border that is nearest to (lat, lon)."""
    if polygon:
        pts = [_local_xy(lat, lon, a, b) for a, b in polygon]
        best, best_d = (0.0, 0.0), math.inf
        for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1], strict=True):
            dx, dy = bx - ax, by - ay
            t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, (-ax * dx - ay * dy) / (dx * dx + dy * dy)))
            qx, qy = ax + t * dx, ay + t * dy
            if math.hypot(qx, qy) < best_d:
                best, best_d = (qx, qy), math.hypot(qx, qy)
        return _from_xy(lat, lon, *best)
    x, y = _local_xy(center[0], center[1], lat, lon)
    d = math.hypot(x, y)
    ux, uy = (x / d, y / d) if d else (0.0, 1.0)  # at the exact center any border point will do: take north
    return _from_xy(center[0], center[1], ux * radius_m, uy * radius_m)


def privacy_margin_m(acc_m: int | None) -> float:
    return min(acc_m or 0, PRIVACY_MARGIN_MAX_M)


def zone_containing(lat: float, lon: float, acc_m: int | None, areas: list[dict]) -> dict | None:
    """The first privacy zone that the point is in, or None. A zone area is {center, radius_m} or {polygon}."""
    margin = privacy_margin_m(acc_m)
    return next((a for a in areas if signed_distance_m(lat, lon, **a) <= margin), None)


def privacy_edge(ref_lat: float, ref_lon: float, areas: list[dict], start: dict | None = None):
    """A border point of the zones, nearest to a reference point that lies outside them (PRV-01.3, PRV-01.4).

    Only the reference point and the zone shapes decide the result, never a point inside, so the answer says
    nothing about where inside the person was. Where zones overlap, the point moves to the outer border.
    """
    cur = start or min(areas, key=lambda a: signed_distance_m(ref_lat, ref_lon, **a))
    for _ in range(len(areas) + 1):
        edge = border_point(ref_lat, ref_lon, **cur)
        deeper = next((a for a in areas if a is not cur and signed_distance_m(*edge, **a) < -1), None)
        if deeper is None:
            return edge
        cur = deeper
    return None


def zone_size_m(area: dict) -> int:
    """PRV-01.10: radius of a circle, or distance from the center to the farthest corner of a polygon."""
    if area.get("polygon"):
        return bounding_radius_m(polygon_center(area["polygon"]), area["polygon"])
    return area["radius_m"]


def area_bbox(area: dict, margin_m: float) -> tuple[float, float, float, float]:
    """(lat_min, lat_max, lon_min, lon_max) around an area, grown by margin_m: a cheap filter before exact tests."""
    if area.get("polygon"):
        center = polygon_center(area["polygon"])
        reach = bounding_radius_m(center, area["polygon"])
    else:
        center, reach = area["center"], area["radius_m"]
    d_lat = (reach + margin_m) / 111_320
    d_lon = d_lat / max(math.cos(math.radians(center[0])), 0.01)
    return center[0] - d_lat, center[0] + d_lat, center[1] - d_lon, center[1] + d_lon


def area_grid(area: dict, steps: int = 6) -> list[tuple[float, float]]:
    """Evenly spread points inside an area, for drawing it as one heat area (PRV-03.1). At least one point."""
    lat_min, lat_max, lon_min, lon_max = area_bbox(area, 0)
    grid = [
        (lat_min + (lat_max - lat_min) * (i + 0.5) / steps, lon_min + (lon_max - lon_min) * (j + 0.5) / steps)
        for i in range(steps)
        for j in range(steps)
    ]
    inside = [g for g in grid if signed_distance_m(*g, **area) <= 0]
    if inside:
        return inside
    return [polygon_center(area["polygon"]) if area.get("polygon") else tuple(area["center"])]
