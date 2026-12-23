"""Changes to stored history: hide a point, move a wrongly registered phone (DAT-06, ACC-06)."""

from django.db import transaction
from django.db.models import F

from .models import Point, Subject


def refresh_latest(subject: Subject):
    """Point the subject at its newest shown point, after a hide, show or move."""
    latest = (
        Point.objects.filter(subject=subject)
        .annotate(bad=F("flags").bitand(Point.NOT_LATEST))
        .filter(bad=0)
        .order_by("-recorded_at")
        .first()
    )
    if subject.latest_point_id != (latest and latest.pk):
        subject.latest_point = latest
        subject.save(update_fields=["latest_point"])


def set_hidden(point: Point, hidden: bool):
    """DAT-06: a flag, never a delete, so the owner can undo it."""
    point.flags = point.flags | Point.HIDDEN if hidden else point.flags & ~Point.HIDDEN
    point.save(update_fields=["flags"])
    refresh_latest(point.subject)


@transaction.atomic
def move_device(device, to_subject: Subject):
    """ACC-06.3: a phone set up under the wrong person goes, with its points, to the right one.

    The phone's credential names the old user, so it is revoked; the new person scans a new QR code.
    """
    from django.utils import timezone

    old = device.subject
    device.points.update(subject=to_subject)
    device.subject = to_subject
    device.revoked_at = device.revoked_at or timezone.now()
    device.save(update_fields=["subject", "revoked_at"])
    refresh_latest(old)
    refresh_latest(to_subject)
