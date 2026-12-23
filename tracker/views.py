"""HTTP views: phone receive, dashboard (Spanish, usted), map tiles, API v1."""

import base64
import json
import logging
import re
import secrets as stdlib_secrets
from datetime import datetime, timedelta

import segno
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.core.cache import cache
from django.db import DatabaseError
from django.db.models import Min
from django.db.models.functions import Substr
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.gzip import gzip_page
from django.views.decorators.http import require_GET, require_POST

from . import domain, modes, owntracks, privacy, rules, suggest, tokens
from . import history as history_ops
from .access import can_see, is_own, log_read, visible_subject_ids, visible_subjects
from .models import (
    Alert,
    ApiToken,
    Device,
    DeviceGap,
    IngestReject,
    Place,
    Point,
    ReadLog,
    Ride,
    Rule,
    Share,
    Subject,
    TransitionEvent,
    User,
)

MAX_BODY = 64 * 1024  # contract: larger bodies get 413
HISTORY_MAX_DAYS = 31
# LOC-03.8: the summary keeps one point per this many first characters of "2026-12-15 08:30:4": 10 s. 16 is 1 min.
SUMMARY_SLOT_CHARS = 18
HEAT_CAP_S = 15 * 60  # longest time one point stands for in the heatmap


def app_context(request):
    # HAS_MAP lets the page skip the tile request when no map file is installed (ADR-008).
    return {
        "APP_NAME": settings.APP_NAME,
        "HAS_MAP": (settings.DATA_DIR / "map.pmtiles").exists(),
        "DARK": request.COOKIES.get(THEME_COOKIE) == "dark",  # ACC-07
        "CLOCK24": (clock24 := request.COOKIES.get(CLOCK_COOKIE) == "24"),  # ACC-07.3
        # 12 h by default: what a Costa Rican phone shows. Django prints "a.m."/"p.m." in Spanish.
        "DT_FMT": "j M H:i" if clock24 else "j M g:i a",
    }


def healthz(request):
    return HttpResponse("ok", content_type="text/plain")


# ---- subjects ---------------------------------------------------------------------------------------------


def subject_for(user: User) -> Subject:
    """Every user is a subject (glossary); made on first use so admin-made users need no extra step."""
    subject = Subject.objects.filter(user=user).first()
    if subject:
        return subject
    base = re.sub(r"[^A-Za-z0-9]", "", user.display_name or user.username).upper() or "U"
    taken = set(Subject.objects.values_list("tid", flat=True))
    candidates = [base[:2], *(f"{base[0]}{d}" for d in range(10))]
    tid = next((c for c in candidates if len(c) == 2 and c not in taken), None)
    while tid is None or tid in taken:
        tid = "".join(stdlib_secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(2))
    return Subject.objects.create(user=user, owner=user, name=str(user), tid=tid)


# ---- phone receive (OwnTracks HTTP) ------------------------------------------------------------------------


pub_log = logging.getLogger("dondi.pub")


def _reject(status, reason, username="", device_id=""):
    # One line per refused phone request, so a phone that "sends" but never arrives can be diagnosed.
    # Never log the secret or the body: they hold the password and the location.
    pub_log.warning(
        "pub refused %s reason=%s user=%r device=%r", status, reason, username[:40], device_id[:40]
    )
    headers = {"WWW-Authenticate": 'Basic realm="owntracks"'} if status == 401 else None
    return HttpResponse(status=status, headers=headers)


@csrf_exempt
@require_POST
def pub(request):
    creds = tokens.basic_auth(request.headers.get("Authorization", ""))
    if not creds:
        return _reject(401, "no-credentials", device_id=request.headers.get("X-Limit-D", ""))
    username, secret = creds
    device_id = request.headers.get("X-Limit-D", "")
    device = (
        Device.objects.select_related("subject__user", "subject__owner")
        .filter(subject__user__username=username, ot_device=device_id)
        .first()
    )
    if device is None:
        return _reject(401, "unknown-user-or-device", username, device_id)
    if not tokens.matches(secret, device.secret_hash):
        return _reject(401, "wrong-secret", username, device_id)
    if request.headers.get("X-Limit-U") != username:
        return _reject(403, "user-header-mismatch", username, device_id)  # ACC-02.1
    if device.revoked_at or not device.subject.user.is_active:
        return _reject(403, "revoked-or-inactive", username, device_id)  # ACC-02.2
    if int(request.headers.get("Content-Length") or 0) > MAX_BODY or len(request.body) > MAX_BODY:
        return _reject(413, "body-too-large", username, device_id)
    try:
        response = owntracks.handle(device, request.body)
    except DatabaseError:
        pub_log.exception("pub database error device=%r", device_id[:40])
        return HttpResponse(status=503)  # the phone keeps the point and tries again (OPS-01.2, F7)
    return JsonResponse(response, safe=False)


# ---- login with a rate limit (ACC-01.1) --------------------------------------------------------------------


class RateLimitedLogin(LoginView):
    template_name = "tracker/login.html"
    LIMIT, WINDOW_S = 10, 15 * 60

    def post(self, request, *args, **kwargs):
        key = "login:" + slugify(request.POST.get("username", ""))[:40]
        if cache.get(key, 0) >= self.LIMIT:
            return render(request, self.template_name, {"locked": True}, status=429)
        response = super().post(request, *args, **kwargs)
        if not request.user.is_authenticated:
            cache.set(key, cache.get(key, 0) + 1, self.WINDOW_S)
        return response


class OwnPasswordChange(PasswordChangeView):
    """ACC-06.5: each person replaces the first or reset password with their own."""

    template_name = "tracker/password_change.html"
    success_url = reverse_lazy("profile")
    extra_context = {"page": "profile"}

    def form_valid(self, form):
        messages.success(self.request, "Contraseña cambiada.")
        return super().form_valid(form)


# ---- map ---------------------------------------------------------------------------------------------------


@login_required
def map_view(request):
    subject_for(request.user)
    return render(request, "tracker/map.html", {"page": "map"})


def point_json(p: Point | None) -> dict | None:
    if p is None:
        return None
    return {
        "lat": p.lat,
        "lon": p.lon,
        "acc": p.acc,
        "tst": int(p.recorded_at.timestamp()),
        "speed_kmh": p.speed_kmh,
        "course": p.course,
        "battery": p.battery,
        "battery_state": p.battery_state,
        "manual": p.trigger == "u",
    }


@login_required
@require_GET
def state_json(request):
    """LOC-01, LOC-02, DEV-01, COM-01: latest point of each visible subject."""
    user = request.user
    history_ids = visible_subject_ids(user, "history")
    subjects = visible_subjects(user, "live").select_related("latest_point", "user").order_by("id")
    now = timezone.now()
    items = []
    for s in subjects:
        p = s.latest_point
        contact = s.user if s.user and not is_own(user, s) else None
        items.append(
            {
                "id": s.id,
                "name": s.name,
                "tid": s.tid,
                "own": is_own(user, s),
                "point": point_json(p),
                "age_s": int((now - p.recorded_at).total_seconds()) if p else None,
                "history": s.id in history_ids,
                "phone": contact.phone if contact else "",
                "whatsapp": bool(contact and contact.phone and contact.whatsapp),
                "signal": bool(contact and contact.phone and contact.signal),
            }
        )
    log_read([s for s in subjects if s.latest_point_id], "live", reader=user)
    places = [
        {
            "name": pl.name,
            "lat": pl.lat,
            "lon": pl.lon,
            "radius_m": pl.radius_m,
            "polygon": pl.polygon,
            "privacy": pl.kind == Place.PRIVACY,
        }
        for pl in Place.objects.filter(owner=user, approved=True)
    ]
    return JsonResponse({"subjects": items, "places": places, "now": int(now.timestamp())})


@login_required
@require_POST
def request_location(request, subject_id):
    """COM-02.2: needs a live share, like the map itself."""
    if not can_see(request.user, subject_id, "live"):
        raise Http404
    owntracks.request_location(get_object_or_404(Subject, pk=subject_id))
    messages.success(request, "Se pidió la ubicación. Llega con el próximo envío del teléfono.")
    return redirect("map")


# ---- history ------------------------------------------------------------------------------------------------


@login_required
def history(request):
    subjects = visible_subjects(request.user, "history").order_by("name")
    today = timezone.localdate()
    return render(
        request,
        "tracker/history.html",
        {"page": "history", "subjects": subjects, "today": today.isoformat(),
         "month_ago": (today - timedelta(days=30)).isoformat()},  # LOC-03.5: the default range is 1 month
    )  # fmt: skip


def _local_day(value: str, end=False) -> datetime:
    day = datetime.strptime(value, "%Y-%m-%d").date()
    start = timezone.make_aware(datetime.combine(day, datetime.min.time()))
    return start + timedelta(days=1) if end else start


@gzip_page  # a month of move mode is several MB of JSON; here only, because map tiles use HTTP ranges
@login_required
@require_GET
def route_json(request):
    """LOC-03.1, LOC-03.2: route for a subject and a date range. `summary=1` thins it (LOC-03.8)."""
    try:
        subject_id = int(request.GET["subject"])
        start = _local_day(request.GET["from"])
        end = _local_day(request.GET.get("to") or request.GET["from"], end=True)
    except (KeyError, ValueError) as exc:
        raise Http404 from exc
    if not can_see(request.user, subject_id, "history") or end <= start:
        raise Http404
    end = min(end, start + timedelta(days=HISTORY_MAX_DAYS))
    subject = Subject.objects.get(pk=subject_id)
    in_range = Point.objects.filter(subject_id=subject_id, recorded_at__gte=start, recorded_at__lt=end)
    if request.GET.get("summary"):
        # Substr, not TruncMinute: that one calls Python for each row. Grouping by flags too keeps the border points
        # of privacy zones. The code below gives each kept point the time up to the next one, so the heat adds up.
        slots = in_range.annotate(slot=Substr("recorded_at", 1, SUMMARY_SLOT_CHARS)).values("slot", "flags")
        in_range = Point.objects.filter(id__in=slots.annotate(first=Min("id")).values("first"))
    rows = in_range.order_by("recorded_at").values_list(
        "id", "lat", "lon", "recorded_at", "acc", "flags", "speed_kmh"
    )
    own = is_own(request.user, subject)
    seq, hidden = [], []
    for pid, lat, lon, at, acc, flags, speed in rows:
        if flags & Point.HIDDEN:
            hidden.append({"id": pid, "tst": int(at.timestamp())})
        if flags & Point.NOT_SHOWN:
            continue
        seq.append(
            {"id": pid, "lat": lat, "lon": lon, "tst": int(at.timestamp()), "acc": acc, "speed_kmh": speed,
             "flags": flags}
        )  # fmt: skip
    for here, after in zip(seq, [*seq[1:], None][: len(seq)], strict=True):  # an empty day has no pairs
        # LOC-04.1: heat = time spent. A still phone reports each 15 min (research F5), so cap at that.
        spent = (after["tst"] - here["tst"]) if after else 60
        here["w"] = round(min(max(spent, 0), HEAT_CAP_S) / HEAT_CAP_S, 3)
    zones = _zone_heat(subject, seq, own, end)
    # PRV-02.1: another user never gets a stored point inside a privacy zone. PRV-01.3: the owner does.
    shown = [p for p in seq if own or not p["flags"] & Point.PRIVACY_HIDDEN]
    points = [{k: v for k, v in p.items() if k != "flags"} for p in shown]
    coords = [[p["lon"], p["lat"]] for p in points]
    log_read([subject], "history", reader=request.user, period=(start, end))
    return JsonResponse(
        {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {
                "points": points,
                "own": own,
                "hidden": hidden if own else [],
                "zones": zones,
                "rides": _rides_json(subject, start, end),
                "ride_types": Ride.TYPES if own else [],
            },
        }
    )


def _rides_json(subject, start: datetime, end: datetime) -> list[dict]:
    """DRV-08.5: times, distance, speed and type only. The page finds A and B among the points it may show."""
    labels = dict(Ride.TYPES)
    rows = (
        Ride.objects.filter(subject=subject, started_at__lt=end)
        .exclude(ended_at__lt=start)
        .select_related("subject__user")
        .order_by("started_at")
    )
    return [
        {
            "id": r.id,
            "from": int(r.started_at.timestamp()),
            "to": int(r.ended_at.timestamp()) if r.ended_at else None,
            "km": round(r.distance_m / 1000, 1),
            "kmh": round(r.avg_moving_kmh) if r.avg_moving_kmh is not None else None,
            "type": r.ride_type(),
            "label": labels.get(r.ride_type(), "Sin tipo"),
        }
        for r in rows
    ]


def _zone_heat(subject, seq: list[dict], own: bool, end: datetime) -> list[dict]:
    """PRV-03: the time spent inside privacy zones, as heat spread over each zone (grid points with a weight).

    Time comes from stored points inside a zone (only another user's view counts them: the owner sees them as
    points) and from the time between an entry border point and the exit border point. Border points get no
    weight of their own for that time, so it is not counted twice.
    """
    areas = privacy.areas_of(subject.owner_id)
    if not areas:
        return []
    weight = [0.0] * len(areas)

    def nearest(lat, lon):
        return min(range(len(areas)), key=lambda i: abs(domain.signed_distance_m(lat, lon, **areas[i])))

    stay = None  # the entry border point of a stay that has not ended
    for p in seq:
        if stay is not None:
            weight[nearest(stay["lat"], stay["lon"])] += max(p["tst"] - stay["tst"], 0) / HEAT_CAP_S
            stay = None
        elif p["flags"] & Point.PRIVACY_EDGE:
            stay, p["w"] = p, 0.0
        if not own and p["flags"] & Point.PRIVACY_HIDDEN:
            weight[nearest(p["lat"], p["lon"])] += p["w"]
    if stay is not None:  # still inside: count until the phone was last heard from, never past the period
        alive = max((d.last_point_at for d in subject.devices.all() if d.last_point_at), default=None)
        until = min(timezone.now(), end, alive or end).timestamp()
        weight[nearest(stay["lat"], stay["lon"])] += max(until - stay["tst"], 0) / HEAT_CAP_S
    out = []
    for area, w in zip(areas, weight, strict=True):
        if w > 0:
            grid = domain.area_grid(area)
            out += [{"lat": la, "lon": lo, "w": round(w / len(grid), 3)} for la, lo in grid]
    return out


@login_required
@require_POST
def point_action(request, point_id, action):
    """DAT-06: only the owner hides or shows a point. A history share does not allow it."""
    point = get_object_or_404(Point.objects.select_related("subject"), pk=point_id)
    if not is_own(request.user, point.subject) or action not in ("hide", "show"):
        raise Http404
    history_ops.set_hidden(point, action == "hide")
    return JsonResponse({"ok": True, "hidden": action == "hide"})


@login_required
@require_POST
def ride_type(request, ride_id):
    """DRV-04.4: only the person who rode (or the owner) sets the type, and only after the ride has ended."""
    ride = get_object_or_404(Ride.objects.select_related("subject__user"), pk=ride_id)
    kind = request.POST.get("type", "")
    if not is_own(request.user, ride.subject) or ride.ended_at is None or kind not in dict(Ride.TYPES):
        raise Http404
    ride.user_type = kind
    ride.save(update_fields=["user_type"])
    return JsonResponse({"ok": True, "type": kind, "label": dict(Ride.TYPES)[kind]})


# ---- map tiles (ADR-008): one local PMTiles file, read with HTTP ranges ------------------------------------


@login_required
def tiles(request):
    path = settings.DATA_DIR / "map.pmtiles"
    if not path.exists():
        raise Http404("map file missing; run tools/get_map.sh")
    size = path.stat().st_size
    match = re.fullmatch(r"bytes=(\d+)-(\d*)", request.headers.get("Range", ""))
    if not match:
        return FileResponse(path.open("rb"), content_type="application/octet-stream")
    start = int(match.group(1))
    end = min(int(match.group(2) or size - 1), size - 1, start + 16 * 1024 * 1024)
    if start >= size or end < start:
        return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
    with path.open("rb") as f:
        f.seek(start)
        data = f.read(end - start + 1)
    return HttpResponse(
        data,
        status=206,
        content_type="application/octet-stream",
        headers={"Content-Range": f"bytes {start}-{end}/{size}", "Accept-Ranges": "bytes"},
    )


# ---- shares (CTL-01 to CTL-05) ------------------------------------------------------------------------------

DURATIONS = {"1h": timedelta(hours=1), "8h": timedelta(hours=8), "24h": timedelta(hours=24), "always": None}


class ShareForm(forms.Form):
    receiver = forms.ModelChoiceField(queryset=User.objects.none(), label="Con quién")
    live = forms.BooleanField(required=False, initial=True, label="Ubicación en vivo")
    history = forms.BooleanField(required=False, label="Historial")
    alerts = forms.BooleanField(required=False, label="Alertas")
    duration = forms.ChoiceField(
        choices=[("always", "Hasta que lo detenga"), ("1h", "1 hora"), ("8h", "8 horas"), ("24h", "24 horas"),
                 ("until", "Hasta una fecha")],
        label="Por cuánto tiempo",
    )  # fmt: skip
    until = forms.DateTimeField(
        required=False, label="Fecha de fin", widget=forms.DateTimeInput(attrs={"type": "datetime-local"})
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["receiver"].queryset = (
            User.objects.filter(is_active=True).exclude(pk=user.pk).order_by("username")
        )

    def clean(self):
        data = super().clean()
        if not (data.get("live") or data.get("history") or data.get("alerts")):
            raise forms.ValidationError("Elija al menos un permiso.")
        if data.get("duration") == "until" and (not data.get("until") or data["until"] <= timezone.now()):
            raise forms.ValidationError("La fecha de fin debe estar en el futuro.")
        return data


@login_required
def shares(request):
    me = subject_for(request.user)
    form = ShareForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        now = timezone.now()
        d = form.cleaned_data
        ends = (
            d["until"]
            if d["duration"] == "until"
            else (now + DURATIONS[d["duration"]] if DURATIONS[d["duration"]] else None)
        )
        Share.objects.create(
            subject=me, receiver=d["receiver"], live=d["live"], history=d["history"], alerts=d["alerts"],
            starts_at=now, ends_at=ends,
        )  # fmt: skip
        messages.success(request, f"Ahora {d['receiver']} puede ver lo que eligió.")
        return redirect("shares")
    now = timezone.now()
    active = Share.objects.filter(revoked_at__isnull=True).exclude(ends_at__lte=now)
    return render(
        request,
        "tracker/shares.html",
        {
            "page": "shares",
            "form": form,
            "mine": active.filter(subject__owner=request.user).select_related(
                "receiver", "subject"
            ),  # CTL-04
            "received": active.filter(receiver=request.user).select_related("subject"),
        },
    )


@login_required
@require_POST
def share_stop(request, share_id):
    share = get_object_or_404(Share, pk=share_id, subject__owner=request.user, revoked_at__isnull=True)
    share.revoked_at = timezone.now()  # CTL-03.1: the next request already checks it
    share.save(update_fields=["revoked_at"])
    messages.success(
        request, "Se detuvo. La app del teléfono de la otra persona puede seguir mostrando el último punto."
    )
    return redirect("shares")


@login_required
def reads(request):
    since = timezone.now() - timedelta(days=90)  # CTL-05.2
    rows = (
        ReadLog.objects.filter(subject__owner=request.user, last_at__gte=since)
        .select_related("reader", "token", "subject")
        .order_by("-last_at")[:500]
    )
    return render(request, "tracker/reads.html", {"page": "reads", "rows": rows})


# ---- places (LOC-07.1) --------------------------------------------------------------------------------------


class PlaceForm(forms.Form):
    name = forms.CharField(max_length=80, label="Nombre")
    kind = forms.ChoiceField(choices=Place.KINDS, label="Tipo")
    lat = forms.FloatField(min_value=-90, max_value=90, widget=forms.HiddenInput)
    lon = forms.FloatField(min_value=-180, max_value=180, widget=forms.HiddenInput)
    radius_m = forms.IntegerField(
        min_value=20, max_value=50000, required=False, label="Radio (m)", initial=150
    )
    polygon = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_polygon(self):
        raw = self.cleaned_data["polygon"]
        if not raw:
            return None
        try:
            poly = json.loads(raw)
            assert isinstance(poly, list) and 3 <= len(poly) <= 200
            return [[float(a), float(b)] for a, b in poly if -90 <= a <= 90 and -180 <= b <= 180]
        except (ValueError, TypeError, AssertionError) as exc:
            raise forms.ValidationError("Polígono no válido.") from exc

    def clean(self):
        data = super().clean()
        if not data.get("polygon") and not data.get("radius_m"):
            raise forms.ValidationError("Dibuje un polígono o indique un radio.")
        if data.get("kind") == Place.PRIVACY:  # PRV-01.10
            area = place_area_of(data)
            if domain.zone_size_m(area) > domain.PRIVACY_ZONE_MAX_M:
                raise forms.ValidationError(
                    f"Una zona privada mide como máximo {domain.PRIVACY_ZONE_MAX_M} m desde el centro."
                )
        return data


def place_area_of(data: dict) -> dict:
    if data["polygon"]:
        return {"polygon": data["polygon"]}
    return {"center": (data["lat"], data["lon"]), "radius_m": data["radius_m"]}


def new_ot_tst() -> int:
    """A unique waypoint tst. Android keys regions by it (research §3.4)."""
    tst = int(timezone.now().timestamp())
    while Place.objects.filter(ot_tst=tst).exists():
        tst += 1
    return tst


@login_required
def places(request):
    form = PlaceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        lat, lon = domain.polygon_center(d["polygon"]) if d["polygon"] else (d["lat"], d["lon"])
        Place.objects.create(
            owner=request.user, name=d["name"], kind=d["kind"], lat=lat, lon=lon,
            radius_m=None if d["polygon"] else d["radius_m"], polygon=d["polygon"], ot_tst=new_ot_tst(),
        )  # fmt: skip
        if d["kind"] == Place.PRIVACY:
            hidden, _ = privacy.rescan(request.user.id, place_area_of({**d, "lat": lat, "lon": lon}))
            messages.success(
                request,
                f"Zona privada guardada. {hidden} puntos guardados dentro quedaron ocultos para los demás; "
                "no se borró nada.",
            )
        else:
            messages.success(request, "Lugar guardado. Los teléfonos lo reciben en su próximo envío.")
        return redirect("places")
    mine = list(Place.objects.filter(owner=request.user).order_by("name"))
    for p in mine:  # JSON built here: the Spanish locale would print 9,93 in a template (LANGUAGE_CODE es)
        p.json = json.dumps(
            {
                "lat": p.lat,
                "lon": p.lon,
                "radius_m": p.radius_m,
                "polygon": p.polygon,
                "name": p.name,
                "privacy": p.kind == Place.PRIVACY,
            }
        )
    suggested = suggest.suggestions(request.user, subject_for(request.user))  # LOC-12: own data only
    for g in suggested:
        g["json"] = json.dumps({k: g[k] for k in ("lat", "lon", "radius_m")})
    return render(
        request,
        "tracker/places.html",
        {
            "page": "places",
            "form": form,
            "places": mine,
            "suggested": suggested,
            "zone_max_m": domain.PRIVACY_ZONE_MAX_M,
        },
    )


@login_required
@require_POST
def place_action(request, place_id, action):
    place = get_object_or_404(Place, pk=place_id, owner=request.user)
    if action == "delete":
        was_zone, area = place.kind == Place.PRIVACY, rules.place_area(place)
        place.delete()
        if was_zone:  # PRV-02.3: the points that no other zone covers come back
            _, shown = privacy.rescan(request.user.id, area)
            messages.success(request, f"Zona privada borrada. {shown} puntos volvieron a mostrarse.")
    elif action == "approve":
        place.approved = True
        place.save(update_fields=["approved"])
    else:
        raise Http404
    return redirect("places")


# ---- rules and alerts (LOC-05, LOC-07, DEV-02) --------------------------------------------------------------


class RuleForm(forms.Form):
    subject = forms.ModelChoiceField(queryset=Subject.objects.none(), label="Persona")
    kind = forms.ChoiceField(choices=Rule.KINDS, label="Cuando")
    place = forms.ModelChoiceField(queryset=Place.objects.none(), required=False, label="Lugar")
    days = forms.MultipleChoiceField(
        choices=list(enumerate(["Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"])),
        required=False, widget=forms.CheckboxSelectMultiple, label="Días (zona segura)",
    )  # fmt: skip
    start = forms.TimeField(required=False, label="Desde", widget=forms.TimeInput(attrs={"type": "time"}))
    end = forms.TimeField(required=False, label="Hasta", widget=forms.TimeInput(attrs={"type": "time"}))

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["subject"].queryset = visible_subjects(user, "alerts").order_by("name")
        self.fields["place"].queryset = (
            Place.objects.filter(owner=user, approved=True).exclude(kind=Place.PRIVACY).order_by("name")
        )  # PRV-01.6

    def clean(self):
        data = super().clean()
        if data.get("kind") != Rule.BATTERY and not data.get("place"):
            raise forms.ValidationError("Esta alerta necesita un lugar.")
        return data


@login_required
def alerts(request):
    form = RuleForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        params = {}
        if d["kind"] == Rule.OUTSIDE:
            if d["days"]:
                params["days"] = [int(x) for x in d["days"]]
            if d["start"] and d["end"]:
                params.update({"from": d["start"].strftime("%H:%M"), "to": d["end"].strftime("%H:%M")})
        Rule.objects.create(
            receiver=request.user, subject=d["subject"], kind=d["kind"],
            place=d["place"] if d["kind"] != Rule.BATTERY else None, params=params,
        )  # fmt: skip
        messages.success(request, "Alerta creada.")
        return redirect("alerts")
    allowed = visible_subject_ids(request.user, "alerts")
    rules = Rule.objects.filter(receiver=request.user).select_related("subject", "place").order_by("-id")
    for r in rules:
        r.paused = r.subject_id not in allowed  # the share was stopped: the rule stays but fires nothing
    recent = Alert.objects.filter(receiver=request.user).order_by("-created_at")[:100]
    return render(
        request, "tracker/alerts.html", {"page": "alerts", "form": form, "rules": rules, "recent": recent}
    )


@login_required
@require_POST
def rule_delete(request, rule_id):
    get_object_or_404(Rule, pk=rule_id, receiver=request.user).delete()
    return redirect("alerts")


# ---- devices and phone setup (ACC-02, ACC-03) ---------------------------------------------------------------


class DeviceForm(forms.Form):
    label = forms.CharField(max_length=60, label="Nombre del teléfono", initial="Mi teléfono")


def owntracks_config_url(request, user, subject, device, secret) -> str:
    base = settings.PUBLIC_URL or request.build_absolute_uri("/").rstrip("/")
    config = {
        "_type": "configuration",
        "mode": 3,  # HTTP
        "url": f"{base}/pub",
        "auth": True,
        "username": user.username,
        "password": secret,
        "deviceId": device.ot_device,
        "tid": subject.tid,
        "extendedData": True,
        "cmd": True,
        # On only for automatic move mode (DRV-07); the server sends nothing but the `monitoring` key.
        "remoteConfiguration": settings.AUTO_MOVE_MODE,
    }
    return "owntracks:///config?inline=" + base64.b64encode(json.dumps(config).encode()).decode()


def new_device_page(request, user, label, page):
    """Make a phone for `user` and show its QR code. The secret shows once (ACC-03.2); only its hash is kept."""
    subject = subject_for(user)
    ot_device = slugify(label)[:30] or "phone"
    n = 1
    while Device.objects.filter(subject=subject, ot_device=ot_device).exists():
        n += 1
        ot_device = f"{slugify(label)[:26]}-{n}"
    secret = tokens.new_secret()
    device = Device.objects.create(
        subject=subject, label=label, ot_device=ot_device, secret_hash=tokens.digest(secret)
    )
    url = owntracks_config_url(request, user, subject, device, secret)
    qr = segno.make(url, error="m").svg_inline(scale=4)
    context = {"page": page, "device": device, "qr": qr, "url": url, "owner": user}
    return render(request, "tracker/device_qr.html", context)


@login_required
def devices(request):
    subject = subject_for(request.user)
    form = DeviceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        return new_device_page(request, request.user, form.cleaned_data["label"], "devices")
    mine = list(subject.devices.order_by("-created_at"))
    for (
        d
    ) in mine:  # DRV-07.5: show if the phone is in move mode now, so the owner knows what the switch stops
        last = d.points.order_by("-recorded_at").values_list("monitoring", flat=True).first()
        d.in_move_mode = last == modes.MOVE
        d.point_count = d.points.count() if d.revoked_at else None
        d.deletable = bool(d.revoked_at) and not has_data(d)  # DEV-05.1
    return render(
        request,
        "tracker/devices.html",
        {"page": "devices", "form": form, "devices": mine, "intervals": modes.MOVE_INTERVALS,
         "auto_move_server": settings.AUTO_MOVE_MODE, "revoked": [d for d in mine if d.revoked_at]},
    )  # fmt: skip


def has_data(device) -> bool:
    """DEV-05: a phone's points and transitions carry places and times; deleting it would delete them (CASCADE)."""
    return device.points.exists() or TransitionEvent.objects.filter(device=device).exists()


@login_required
@require_POST
def device_delete(request, device_id):
    """DEV-05.1: only a revoked phone of the user's own, with no data, goes. Nothing else can be deleted here."""
    device = get_object_or_404(Device, pk=device_id, subject__owner=request.user, revoked_at__isnull=False)
    if has_data(device):
        messages.error(request, "Ese teléfono tiene puntos guardados: eliminarlo borraría su historial.")
    else:
        label = device.label
        device.delete()
        messages.success(request, f"Se eliminó «{label}».")
    return redirect("devices")


@login_required
@require_POST
def device_rename(request, device_id):
    """DEV-04.1: only the owner renames a phone. The OwnTracks device ID stays, so the phone needs no new setup."""
    device = get_object_or_404(Device, pk=device_id, subject__owner=request.user)
    form = DeviceForm(request.POST)
    if form.is_valid():
        device.label = form.cleaned_data["label"].strip()
        device.save(update_fields=["label"])
        messages.success(request, f"Nombre cambiado a «{device.label}».")
    else:
        messages.error(request, "Escriba un nombre de 1 a 60 caracteres.")
    return redirect("devices")


@login_required
@require_POST
def device_move_settings(request, device_id):
    """DRV-07.5, DRV-07.6: only the owner of the phone changes its move mode settings."""
    device = get_object_or_404(Device, pk=device_id, subject__owner=request.user, revoked_at__isnull=True)
    raw = request.POST.get("move_interval_s", "")
    if raw and (not raw.isdigit() or int(raw) not in modes.MOVE_INTERVALS):
        raise Http404
    modes.change_settings(device, request.POST.get("auto_move") == "on", int(raw) if raw else None)
    messages.success(request, f"{device.label}: guardado. El teléfono lo aplica en su próximo envío.")
    return redirect("devices")


@login_required
@require_POST
def device_revoke(request, device_id):
    device = get_object_or_404(Device, pk=device_id, subject__owner=request.user, revoked_at__isnull=True)
    device.revoked_at = timezone.now()
    device.save(update_fields=["revoked_at"])
    return redirect("devices")


THEME_COOKIE = "theme"
CLOCK_COOKIE = "clock"
THEME_COOKIE_AGE_S = 400 * 24 * 3600  # browsers cap cookie life near 400 days


class ProfileForm(forms.ModelForm):
    clock_24 = forms.BooleanField(required=False, label="Reloj de 24 horas (14:05)")  # ACC-07.3: a cookie too
    dark_theme = forms.BooleanField(
        required=False, label="Tema oscuro"
    )  # ACC-07: kept in a cookie, not the model

    class Meta:
        model = User
        fields = ["display_name", "phone", "whatsapp", "signal", "ntfy_topic", "drive_role"]
        labels = {
            "display_name": "Nombre visible",
            "phone": "Teléfono (+506…)",
            "whatsapp": "Mostrar WhatsApp",
            "signal": "Mostrar Signal",
            "ntfy_topic": "Tema de ntfy (avisos push)",
            "drive_role": "En un recorrido en carro, por defecto usted va como",
        }
        help_texts = {
            "phone": "Con el código del país, por ejemplo +50688887777.",
            "ntfy_topic": "Su tema personal para recibir avisos en el teléfono.",
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].replace(" ", "")
        if phone and not re.fullmatch(r"\+\d{8,15}", phone):
            raise forms.ValidationError("Use el formato +50688887777.")
        return phone

    def clean_ntfy_topic(self):
        topic = self.cleaned_data["ntfy_topic"]
        if topic and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", topic):
            raise forms.ValidationError("Solo letras, números, guion y guion bajo.")
        return topic


@login_required
def profile(request):
    initial = {
        "dark_theme": request.COOKIES.get(THEME_COOKIE) == "dark",
        "clock_24": request.COOKIES.get(CLOCK_COOKIE) == "24",
    }
    form = ProfileForm(request.POST or None, instance=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        subject = subject_for(request.user)
        subject.name = str(request.user)
        subject.save(update_fields=["name"])
        messages.success(request, "Perfil guardado.")
        response = redirect("profile")
        # ACC-07.2: a cookie, not an account field, so each phone or computer keeps its own look.
        for name, field, value in ((THEME_COOKIE, "dark_theme", "dark"), (CLOCK_COOKIE, "clock_24", "24")):
            if form.cleaned_data[field]:
                response.set_cookie(
                    name, value, max_age=THEME_COOKIE_AGE_S, samesite="Lax", secure=request.is_secure()
                )
            else:
                response.delete_cookie(name, samesite="Lax")
        return response
    return render(request, "tracker/profile.html", {"page": "profile", "form": form})


# ---- API v1 (API-01) ----------------------------------------------------------------------------------------


@login_required
def api_tokens(request):
    new_token = None
    if request.method == "POST":
        name = request.POST.get("name", "").strip()[:80] or "Sin nombre"
        new_token = tokens.new_secret()
        ApiToken.objects.create(
            owner=request.user, name=name, prefix=new_token[:8], hash=tokens.digest(new_token)
        )
    rows = ApiToken.objects.filter(owner=request.user).order_by("-created_at")
    return render(request, "tracker/tokens.html", {"page": "tokens", "rows": rows, "new_token": new_token})


@login_required
@require_POST
def api_token_revoke(request, token_id):
    token = get_object_or_404(ApiToken, pk=token_id, owner=request.user, revoked_at__isnull=True)
    token.revoked_at = timezone.now()
    token.save(update_fields=["revoked_at"])
    return redirect("api_tokens")


def _bearer(request) -> ApiToken | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = (
        ApiToken.objects.select_related("owner")
        .filter(hash=tokens.digest(header[7:]), revoked_at__isnull=True)
        .first()
    )
    if token is None or not token.owner.is_active:
        return None
    ApiToken.objects.filter(pk=token.pk).update(last_used_at=timezone.now())
    return token


@require_GET
def api_subjects(request):
    token = _bearer(request)
    if token is None:
        return JsonResponse({"error": "unauthorized"}, status=401)
    subjects = visible_subjects(token.owner, "live").order_by("id")
    return JsonResponse(
        {"subjects": [{"id": s.id, "name": s.name, "tid": s.tid, "kind": s.kind} for s in subjects]}
    )


@require_GET
def api_latest(request, subject_id):
    token = _bearer(request)
    if token is None:
        return JsonResponse({"error": "unauthorized"}, status=401)
    if not can_see(token.owner, subject_id, "live"):
        return JsonResponse({"error": "not found"}, status=404)  # same as missing: no ID probing (contract)
    subject = Subject.objects.select_related("latest_point").get(pk=subject_id)
    log_read([subject], "live", token=token)
    p = subject.latest_point
    return JsonResponse(
        {
            "id": subject.id,
            "name": subject.name,
            "point": point_json(p),
            "age_s": int((timezone.now() - p.recorded_at).total_seconds()) if p else None,
        }
    )


# ---- people (ACC-06): the admin adds accounts and phones -----------------------------------------------------


class PersonForm(forms.Form):
    username = forms.RegexField(regex=r"^[a-z0-9_.-]{2,30}$", label="Usuario (minúsculas, sin espacios)")
    display_name = forms.CharField(max_length=80, label="Nombre visible")

    def clean_username(self):
        name = self.cleaned_data["username"]
        if User.objects.filter(username=name).exists():
            raise forms.ValidationError("Ese usuario ya existe.")
        return name


def staff_only(request):
    if not request.user.is_staff:
        raise Http404  # same answer as a missing page


@login_required
def people(request):
    """ACC-06.1. Shows accounts only: names and number of phones. Never locations (P-1)."""
    staff_only(request)
    form = PersonForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        user = User.objects.create_user(d["username"], display_name=d["display_name"])
        subject_for(user)
        return password_page(request, user, created=True)
    rows = list(User.objects.filter(is_active=True).order_by("username"))
    for u in rows:
        u.phone_count = Device.objects.filter(subject__user=u, revoked_at__isnull=True).count()
    context = {
        "page": "people",
        "form": form,
        "rows": rows,
        "my_devices": Device.objects.filter(subject__user=request.user).order_by("-created_at"),
    }
    return render(request, "tracker/people.html", context)


def password_page(request, user, created):
    """ACC-06.1, ACC-06.5: a new random password, shown once on its own page."""
    password = stdlib_secrets.token_urlsafe(9)
    user.set_password(password)
    user.save(update_fields=["password"])
    return render(
        request,
        "tracker/password.html",
        {"page": "people", "person": user, "password": password, "created": created},
    )


@login_required
@require_POST
def people_password(request, user_id):
    """ACC-06.5. A reset lets the admin log in as that person, so the person sees it in their own read log."""
    staff_only(request)
    user = get_object_or_404(User, pk=user_id, is_active=True)
    now = timezone.now()
    if user != request.user:
        ReadLog.objects.create(
            reader=request.user, subject=subject_for(user), scope="password", first_at=now, last_at=now
        )
    return password_page(request, user, created=False)


@login_required
@require_POST
def people_device(request, user_id):
    """ACC-06.2: the admin sets up a phone for another person (for example a parent who never logs in)."""
    staff_only(request)
    user = get_object_or_404(User, pk=user_id, is_active=True)
    label = request.POST.get("label", "").strip()[:60] or f"Teléfono de {user}"
    return new_device_page(request, user, label, "people")


@login_required
@require_POST
def device_move(request, device_id):
    """ACC-06.3: only the admin's OWN phones move. Moving someone else's phone would let the admin read it."""
    staff_only(request)
    device = get_object_or_404(Device, pk=device_id, subject__user=request.user)
    try:
        to_user = User.objects.get(pk=int(request.POST.get("to_user", "")), is_active=True)
    except (ValueError, User.DoesNotExist) as exc:
        raise Http404 from exc
    if to_user == request.user:
        raise Http404
    history_ops.move_device(device, subject_for(to_user))
    messages.success(
        request,
        f"«{device.label}» y sus puntos pasaron a {to_user}. Cree un teléfono nuevo para esa persona y escanee el código.",
    )
    return redirect("people")


# ---- metrics (OPS-04.1) -------------------------------------------------------------------------------------


@require_GET
def metrics(request):
    """Prometheus text for the operator's Grafana. Totals only, never per person; needs a staff user's token.

    A token, not "localhost only": behind `tailscale serve` every request comes from 127.0.0.1.
    """
    token = _bearer(request)
    if token is None or not token.owner.is_staff:
        return HttpResponse("unauthorized\n", status=401, content_type="text/plain")
    now = timezone.now()
    hour = now - timedelta(hours=1)
    backups = sorted((settings.DATA_DIR / "backups").glob("dondi-*.sqlite3"), key=lambda p: p.stat().st_mtime)
    backup_age = int(now.timestamp() - backups[-1].stat().st_mtime) if backups else -1
    values = {
        "points_last_hour": Point.objects.filter(received_at__gte=hour).count(),
        "rejects_last_hour": IngestReject.objects.filter(received_at__gte=hour).count(),
        "alerts_push_failed": Alert.objects.filter(ntfy_status="failed").count(),
        "alerts_push_pending": Alert.objects.filter(ntfy_status="pending").count(),
        "devices_active": Device.objects.filter(revoked_at__isnull=True).count(),
        "device_gaps_open": DeviceGap.objects.filter(ended_at__isnull=True).count(),
        "backup_age_seconds": backup_age,  # -1: no backup yet
    }
    body = "".join(f"dondi_{k} {v}\n" for k, v in values.items())
    return HttpResponse(body, content_type="text/plain; version=0.0.4")
