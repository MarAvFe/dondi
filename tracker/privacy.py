"""Privacy zones of one user (PRV-01..03): their areas, and hiding stored points inside them."""

from django.db.models import F

from . import domain, history, rules
from .models import Place, Point, Subject

CHUNK = 500  # SQLite allows few bound values in one query


def areas_of(owner_id: int) -> list[dict]:
    """Areas of the privacy zones that this user made."""
    zones = Place.objects.filter(owner_id=owner_id, kind=Place.PRIVACY, approved=True).order_by("id")
    return [rules.place_area(z) for z in zones]


def rescan(owner_id: int, around: dict) -> tuple[int, int]:
    """Set or clear PRIVACY_HIDDEN on the owner's stored points near one area (PRV-02.1, PRV-02.3).

    Call it after a zone is made or deleted, with that zone's area. A flag, never a delete, so a deleted zone
    brings its points back. Border points are skipped: they stand for the zone and must stay shown (PRV-02.4).
    Returns (points hidden, points shown again).
    """
    areas = areas_of(owner_id)
    lat_min, lat_max, lon_min, lon_max = domain.area_bbox(around, domain.PRIVACY_MARGIN_MAX_M)
    rows = (
        Point.objects.filter(
            subject__owner_id=owner_id, lat__range=(lat_min, lat_max), lon__range=(lon_min, lon_max)
        )
        .annotate(edge=F("flags").bitand(Point.PRIVACY_EDGE))
        .filter(edge=0)
        .values_list("id", "subject_id", "lat", "lon", "acc", "flags")
    )
    hide, show, subjects = [], [], set()
    for pid, subject_id, lat, lon, acc, flags in rows.iterator():
        inside = bool(areas) and domain.zone_containing(lat, lon, acc, areas) is not None
        hidden = bool(flags & Point.PRIVACY_HIDDEN)
        if inside != hidden:
            (hide if inside else show).append(pid)
            subjects.add(subject_id)
    for i in range(0, len(hide), CHUNK):
        Point.objects.filter(id__in=hide[i : i + CHUNK]).update(flags=F("flags").bitor(Point.PRIVACY_HIDDEN))
    for i in range(0, len(show), CHUNK):
        Point.objects.filter(id__in=show[i : i + CHUNK]).update(
            flags=F("flags").bitand(~Point.PRIVACY_HIDDEN & 0xFFFF)
        )
    for subject in Subject.objects.filter(id__in=subjects):
        history.refresh_latest(subject)
    return len(hide), len(show)
