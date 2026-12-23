"""The only read path for other users' data (CTL-01.3, CONSTRAINTS C-1). Default deny (P-1)."""

from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import ReadLog, Share, Subject

LOG_MERGE = timedelta(minutes=10)  # repeated reads within this window extend one log row


def visible_subject_ids(user, scope: str, at=None) -> set[int]:
    """Own subjects plus subjects with an active share of `scope` to `user`. The admin flag changes nothing."""
    if not user.is_authenticated or not user.is_active:
        return set()
    assert scope in Share.SCOPES
    at = at or timezone.now()
    own = Subject.objects.filter(Q(user=user) | Q(owner=user)).values_list("id", flat=True)
    shared = (
        Share.objects.filter(receiver=user, revoked_at__isnull=True, starts_at__lte=at, **{scope: True})
        .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=at))
        .values_list("subject_id", flat=True)
    )
    return set(own) | set(shared)


def visible_subjects(user, scope: str, at=None):
    return Subject.objects.filter(id__in=visible_subject_ids(user, scope, at))


def can_see(user, subject_id: int, scope: str) -> bool:
    return subject_id in visible_subject_ids(user, scope)


def is_own(user, subject) -> bool:
    return subject.user_id == user.id or subject.owner_id == user.id


def log_read(subjects, scope: str, *, reader=None, token=None, period=(None, None)):
    """Record reads of other users' subjects (CTL-05). Own subjects are not logged."""
    now = timezone.now()
    who = reader or token.owner
    for subject in subjects:
        if is_own(who, subject):
            continue
        row = (
            ReadLog.objects.filter(
                reader=reader,
                token=token,
                subject=subject,
                scope=scope,
                last_at__gte=now - LOG_MERGE,
                period_from=period[0],
                period_to=period[1],
            )
            .order_by("-last_at")
            .first()
        )
        if row:
            ReadLog.objects.filter(pk=row.pk).update(last_at=now, count=row.count + 1)
        else:
            ReadLog.objects.create(
                reader=reader,
                token=token,
                subject=subject,
                scope=scope,
                first_at=now,
                last_at=now,
                period_from=period[0],
                period_to=period[1],
            )
