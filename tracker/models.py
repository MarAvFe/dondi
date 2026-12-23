"""Data model (docs/data-model.md). Positions are lat/lon floats; areas are JSON lists of [lat, lon] (ADR-005)."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    display_name = models.CharField(max_length=80, blank=True)
    phone = models.CharField(max_length=20, blank=True, help_text="E.164, for example +50688887777 (COM-01)")
    whatsapp = models.BooleanField(default=True)
    signal = models.BooleanField(default=False)
    ntfy_topic = models.CharField(max_length=64, blank=True, help_text="Personal ntfy topic for push alerts")
    # DRV-04.3: the type a "drive" ride gets until the user changes it
    drive_role = models.CharField(
        max_length=10, choices=[("driver", "Conductor"), ("passenger", "Acompañante")], default="driver"
    )

    def __str__(self):
        return self.display_name or self.username


class Subject(models.Model):
    """A person or a thing whose location the server keeps (glossary)."""

    PERSON, THING = "person", "thing"
    kind = models.CharField(max_length=8, choices=[(PERSON, "person"), (THING, "thing")], default=PERSON)
    user = models.OneToOneField(User, null=True, blank=True, on_delete=models.CASCADE, related_name="subject")
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="owned_subjects")
    name = models.CharField(max_length=80)
    # OwnTracks tracker ID: max 2 letters or digits, unique on the server (research F2, F3).
    tid = models.CharField(max_length=2, unique=True)
    battery_limit_pct = models.PositiveSmallIntegerField(default=15)  # DEV-02.1
    latest_point = models.ForeignKey(
        "Point", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    def __str__(self):
        return self.name


class Device(models.Model):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="devices")
    label = models.CharField(max_length=80)
    ot_device = models.CharField(max_length=40, help_text="OwnTracks device ID (X-Limit-D)")
    secret_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    last_point_at = models.DateTimeField(null=True, blank=True)
    status = models.JSONField(default=dict, blank=True)  # last `_type: status` android object (DEV-03.3)
    status_at = models.DateTimeField(null=True, blank=True)
    sync = models.JSONField(default=dict, blank=True)  # what the last POST responses sent (architecture §4)
    in_privacy_zone = models.BooleanField(default=False)  # PRV-01.3: the last point was inside a zone
    auto_move = models.BooleanField(default=True)  # DRV-07.5: the owner's switch for this phone
    # DRV-07.6: seconds between points in move mode; None = leave the phone's own setting (about 1 s)
    move_interval_s = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["subject", "ot_device"], name="device_per_subject")]

    def __str__(self):
        return self.label


class Point(models.Model):
    LOW_ACCURACY, IMPLAUSIBLE, LATE, IMPORTED, HIDDEN, PRIVACY_EDGE, PRIVACY_HIDDEN = (
        1,
        2,
        4,
        8,
        16,
        32,
        64,
    )  # flags bit set (DAT-02, DAT-03, DAT-06, PRV-01.3, PRV-02.1)
    NOT_SHOWN = LOW_ACCURACY | IMPLAUSIBLE | HIDDEN  # never in routes, heatmaps or the latest point
    NOT_LATEST = (
        NOT_SHOWN | PRIVACY_HIDDEN
    )  # a point inside a privacy zone is never the latest location (PRV-02.2)
    BATTERY_STATES = {0: "unknown", 1: "unplugged", 2: "charging", 3: "full"}

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="points")
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="points")
    recorded_at = models.DateTimeField()  # tst
    device_created_at = models.DateTimeField(null=True, blank=True)  # created_at
    received_at = models.DateTimeField(auto_now_add=True)
    lat = models.FloatField()
    lon = models.FloatField()
    acc = models.IntegerField(null=True, blank=True)
    alt = models.IntegerField(null=True, blank=True)
    vac = models.IntegerField(null=True, blank=True)
    speed_kmh = models.FloatField(null=True, blank=True)
    course = models.SmallIntegerField(null=True, blank=True)
    battery = models.SmallIntegerField(null=True, blank=True)
    battery_state = models.CharField(max_length=10, blank=True)
    conn = models.CharField(max_length=1, blank=True)
    trigger = models.CharField(max_length=4, blank=True)
    monitoring = models.SmallIntegerField(null=True, blank=True)
    provider = models.CharField(max_length=20, blank=True)
    in_regions = models.JSONField(null=True, blank=True)
    flags = models.PositiveSmallIntegerField(default=0)
    extra = models.JSONField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["device", "recorded_at"], name="point_once")]  # DAT-01
        indexes = [models.Index(fields=["subject", "recorded_at"])]

    @property
    def usable(self):
        return not self.flags & self.NOT_SHOWN


class IngestReject(models.Model):
    device = models.ForeignKey(Device, null=True, on_delete=models.CASCADE)
    received_at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=200)
    body = models.TextField()


class TransitionEvent(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    recorded_at = models.DateTimeField()
    event = models.CharField(max_length=5)
    place = models.ForeignKey("Place", null=True, blank=True, on_delete=models.SET_NULL)
    desc = models.CharField(max_length=120, blank=True)
    lat = models.FloatField(null=True)
    lon = models.FloatField(null=True)
    acc = models.IntegerField(null=True)
    trigger = models.CharField(max_length=2, blank=True)


class Share(models.Model):
    """Permission from a subject's owner to one receiver (CTL-01). No row = no access (P-1)."""

    SCOPES = ("live", "history", "alerts")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="shares")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_shares")
    live = models.BooleanField(default=True)
    history = models.BooleanField(default=False)
    alerts = models.BooleanField(default=False)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)  # CTL-02
    revoked_at = models.DateTimeField(null=True, blank=True)  # CTL-03
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def scopes(self):
        return [s for s in self.SCOPES if getattr(self, s)]


class ReadLog(models.Model):
    """One row per reader, subject and scope, extended while reads continue (CTL-05)."""

    reader = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="+")
    token = models.ForeignKey("ApiToken", null=True, on_delete=models.SET_NULL, related_name="+")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="read_logs")
    scope = models.CharField(max_length=10)
    first_at = models.DateTimeField()
    last_at = models.DateTimeField()
    count = models.PositiveIntegerField(default=1)
    period_from = models.DateTimeField(null=True)
    period_to = models.DateTimeField(null=True)


class Place(models.Model):
    DASHBOARD, PHONE = "dashboard", "phone"
    PRIVACY = "privacy"  # PRV-01: the server stores no point inside; phones and rules never see it
    KINDS = [
        ("home", "Casa"),
        ("school", "Escuela"),
        ("work", "Trabajo"),
        ("other", "Otro"),
        (PRIVACY, "Zona privada"),
    ]
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="places")
    name = models.CharField(max_length=80)
    kind = models.CharField(max_length=8, choices=KINDS, default="other")
    lat = models.FloatField()  # center; for polygons the vertex mean
    lon = models.FloatField()
    radius_m = models.PositiveIntegerField(null=True, blank=True)  # circle
    polygon = models.JSONField(null=True, blank=True)  # [[lat, lon], ...]
    ot_tst = models.BigIntegerField(unique=True)  # waypoint tst pushed to phones; returns as transition wtst
    source = models.CharField(max_length=10, default=DASHBOARD)
    approved = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Rule(models.Model):
    ARRIVE, LEAVE, OUTSIDE, BATTERY = "arrive", "leave", "outside", "battery_low"
    KINDS = [(ARRIVE, "Llega"), (LEAVE, "Sale"), (OUTSIDE, "Sale de zona segura"), (BATTERY, "Batería baja")]
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rules")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="rules")
    kind = models.CharField(max_length=12, choices=KINDS)
    place = models.ForeignKey(Place, null=True, blank=True, on_delete=models.CASCADE)
    params = models.JSONField(
        default=dict, blank=True
    )  # outside: {"days": [0..6], "from": "07:00", "to": "14:00"}
    enabled = models.BooleanField(default=True)
    state = models.CharField(max_length=8, default="unknown")
    pending = models.PositiveSmallIntegerField(default=0)  # hysteresis count (LOC-05.2)
    last_point_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Alert(models.Model):
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="alerts")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="+")
    rule = models.ForeignKey(Rule, null=True, blank=True, on_delete=models.SET_NULL)
    kind = models.CharField(max_length=12)
    text = models.CharField(max_length=200)  # place names only, never coordinates (ADR-007)
    place = models.ForeignKey(Place, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    occurred_at = models.DateTimeField()
    inapp_sent_at = models.DateTimeField(null=True, blank=True)
    ntfy_status = models.CharField(max_length=8, default="none")  # none, pending, sent, failed
    ntfy_tries = models.PositiveSmallIntegerField(default=0)
    ntfy_error = models.CharField(max_length=200, blank=True)


class PendingCommand(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="commands")
    action = models.CharField(max_length=20)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)


class DeviceGap(models.Model):
    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="gaps")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)


class ApiToken(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="api_tokens")
    name = models.CharField(max_length=80)
    prefix = models.CharField(max_length=8)
    hash = models.CharField(max_length=64, unique=True)  # SHA-256 (API-01.3)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class Ride(models.Model):
    """DRV-08: a ride from one stop to the next, found by `tracker/rides.py`. Holds no coordinates: the history
    page draws a ride from the points the reader may see, so a ride never shows more than the route does."""

    TYPES = [
        ("on_foot", "A pie"),
        ("bicycle", "Bicicleta"),
        ("driver", "Conductor"),
        ("passenger", "Acompañante"),
        ("motorcycle", "Moto"),
        ("other", "Otro"),
        ("unknown", "Sin tipo"),
    ]
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="rides")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)  # None: the ride goes on
    distance_m = models.FloatField()
    avg_moving_kmh = models.FloatField(null=True, blank=True)
    auto_type = models.CharField(max_length=8)  # on_foot, drive or unknown (rides.classify)
    user_type = models.CharField(max_length=10, choices=TYPES, blank=True)  # DRV-04.4; blank: use auto_type

    class Meta:
        indexes = [models.Index(fields=["subject", "started_at"])]

    def ride_type(self) -> str:
        if self.user_type:
            return self.user_type
        if self.auto_type == "drive":
            return self.subject.user.drive_role if self.subject.user else "driver"
        return self.auto_type
