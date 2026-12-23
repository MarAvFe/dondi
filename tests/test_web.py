"""Dashboard flows: shares, places, rules, phones, tokens, tiles, login (CTL, LOC-07, ACC, API-01, ADR-008)."""

import base64
import json

import pytest
from django.utils import timezone

from tests.conftest import location, place, share
from tracker import tokens
from tracker.models import ApiToken, Device, Place, Point, ReadLog, Rule, Share, Subject, User

PAGES = [
    "/",
    "/historial/",
    "/compartir/",
    "/lecturas/",
    "/lugares/",
    "/alertas/",
    "/telefonos/",
    "/perfil/",
    "/tokens/",
]


@pytest.mark.parametrize("path", PAGES)
def test_pages_render_for_a_new_user(client, db, path):
    user = User.objects.create_user("nuevo", password="clave-larga-123")  # no subject yet: made on first use
    client.force_login(user)
    assert client.get(path).status_code == 200


def test_pages_need_login(client, db):
    for path in PAGES:
        assert client.get(path).status_code == 302


def test_CTL_01_share_flow_and_stop(client, ana, beto):
    client.force_login(ana)
    r = client.post("/compartir/", {"receiver": beto.id, "live": "on", "duration": "8h"})
    assert r.status_code == 302
    s = Share.objects.get()
    assert s.live and not s.history and s.ends_at is not None  # CTL-02: time limit
    client.post(f"/compartir/{s.id}/detener/")
    assert Share.objects.get().revoked_at is not None  # CTL-03


def test_share_needs_a_scope(client, ana, beto):
    client.force_login(ana)
    r = client.post("/compartir/", {"receiver": beto.id, "duration": "always"})
    assert r.status_code == 200 and not Share.objects.exists()


def test_CTL_05_reads_are_logged_and_shown_to_the_owner(client, ana, beto):
    device = Device.objects.create(subject=ana.subject, label="p", ot_device="p", secret_hash="x")
    p = Point.objects.create(
        subject=ana.subject, device=device, recorded_at=timezone.now(), lat=9.955, lon=-84.09
    )
    Subject.objects.filter(pk=ana.subject.pk).update(latest_point=p)
    share(ana.subject, beto, live=True)
    client.force_login(beto)
    client.get("/web/state.json")
    client.get("/web/state.json")
    log = ReadLog.objects.get()
    assert log.reader == beto and log.count == 2  # merged within 10 min
    client.force_login(ana)
    assert "beto" in client.get("/lecturas/").content.decode()
    client.get("/web/state.json")
    assert ReadLog.objects.count() == 1  # own reads are not logged


def test_LOC_03_route_returns_clean_points_and_logs_the_period(client, ana, beto):
    device = Device.objects.create(subject=ana.subject, label="p", ot_device="p", secret_hash="x")
    now = timezone.now()
    Point.objects.create(subject=ana.subject, device=device, recorded_at=now, lat=9.955, lon=-84.09)
    Point.objects.create(subject=ana.subject, device=device, recorded_at=now.replace(microsecond=1), lat=19.0,
                         lon=-84.09, flags=Point.IMPLAUSIBLE)  # fmt: skip
    share(ana.subject, beto, live=False, history=True)
    client.force_login(beto)
    day = timezone.localdate().isoformat()
    data = client.get(f"/web/route.json?subject={ana.subject.id}&from={day}").json()
    assert data["geometry"]["coordinates"] == [[-84.09, 9.955]]
    assert ReadLog.objects.get().period_from is not None


def test_LOC_03_8_summary_keeps_one_point_per_10_s_and_the_heat_adds_up(client, ana, beto):
    device = Device.objects.create(subject=ana.subject, label="p", ot_device="p", secret_hash="x")
    start = timezone.now().replace(second=0, microsecond=0) - timezone.timedelta(minutes=5)
    for s in range(60):
        Point.objects.create(subject=ana.subject, device=device, recorded_at=start + timezone.timedelta(seconds=s),
                             lat=9.955, lon=-84.09 + s / 1e5, flags=Point.HIDDEN if s == 35 else 0)  # fmt: skip
    share(ana.subject, beto, live=False, history=True)
    client.force_login(beto)
    day = start.astimezone(timezone.get_current_timezone()).date().isoformat()
    url = f"/web/route.json?subject={ana.subject.id}&from={day}"
    full = client.get(url).json()["properties"]["points"]
    summary = client.get(url + "&summary=1").json()["properties"]["points"]
    t0 = int(start.timestamp())
    assert [p["tst"] - t0 for p in summary] == [0, 10, 20, 30, 40, 50]
    assert {p["id"] for p in summary} <= {p["id"] for p in full} and len(full) == 59
    assert abs(sum(p["w"] for p in summary) - sum(p["w"] for p in full)) < 0.06  # both about 2 min of 15
    log = ReadLog.objects.get()  # CTL-05: the summary is a read too; the same period extends one row
    assert log.count == 2
    client.get(f"/web/route.json?subject={ana.subject.id}&from=2001-01-01&summary=1")
    assert ReadLog.objects.count() == 2  # another period is another row


def test_LOC_03_9_history_has_no_load_button(client, ana):
    client.force_login(ana)
    html = client.get("/historial/").content.decode()
    form = html[html.index('<form id="history-form"') :].split("</form>")[0]
    assert 'type="submit"' not in form and form.count("required min=") == 2


def test_LOC_03_8_route_is_compressed(client, ana):
    _points(ana.subject, *[(9.955, -84.09)] * 20)
    client.force_login(ana)
    day = (timezone.localdate() - timezone.timedelta(days=1)).isoformat()
    url = f"/web/route.json?subject={ana.subject.id}&from={day}&to={timezone.localdate().isoformat()}"
    assert client.get(url, headers={"accept-encoding": "gzip"})["Content-Encoding"] == "gzip"


def test_LOC_07_1_places_circle_and_polygon(client, ana):
    client.force_login(ana)
    client.post("/lugares/", {"name": "Casa", "kind": "home", "lat": 9.955, "lon": -84.09, "radius_m": 120})
    poly = [[9.965, -84.06], [9.975, -84.06], [9.975, -84.04]]
    client.post(
        "/lugares/", {"name": "Cole", "kind": "school", "lat": 0, "lon": 0, "polygon": json.dumps(poly)}
    )
    casa, cole = Place.objects.get(name="Casa"), Place.objects.get(name="Cole")
    assert casa.radius_m == 120 and casa.ot_tst != cole.ot_tst
    assert cole.polygon == poly and cole.radius_m is None and abs(cole.lat - 9.9717) < 0.001


def test_phone_places_need_approval(client, ana):
    p = place(ana, approved=False, source=Place.PHONE)
    client.force_login(ana)
    client.post(f"/lugares/{p.id}/approve/")
    assert Place.objects.get().approved


def test_LOC_05_rule_needs_alerts_share(client, ana, beto):
    school = place(beto)
    client.force_login(beto)
    r = client.post("/alertas/", {"subject": ana.subject.id, "kind": Rule.ARRIVE, "place": school.id})
    assert r.status_code == 200 and not Rule.objects.exists()
    share(ana.subject, beto, live=False, alerts=True)
    client.post("/alertas/", {"subject": ana.subject.id, "kind": Rule.ARRIVE, "place": school.id})
    assert Rule.objects.get().receiver == beto


def test_paused_rule_is_marked(client, ana, beto):
    s = share(ana.subject, beto, alerts=True)
    Rule.objects.create(receiver=beto, subject=ana.subject, kind=Rule.BATTERY)
    Share.objects.filter(pk=s.pk).update(revoked_at=timezone.now())
    client.force_login(beto)
    assert "En pausa" in client.get("/alertas/").content.decode()


def test_ACC_03_phone_setup_shows_the_secret_once_and_stores_a_hash(client, ana, settings):
    settings.PUBLIC_URL = "https://tracker.tailnet.example"
    client.force_login(ana)
    r = client.post("/telefonos/", {"label": "Pixel de Ana"})
    html = r.content.decode()
    assert "<svg" in html
    url = html.split('href="owntracks:///config?inline=')[1].split('"')[0]
    assert (
        f'<textarea readonly rows="4">owntracks:///config?inline={url}</textarea>' in html
    )  # ACC-03.3: same URL
    config = json.loads(base64.b64decode(url))
    device = Device.objects.get()
    assert config["url"] == "https://tracker.tailnet.example/pub"
    assert config["remoteConfiguration"] is settings.AUTO_MOVE_MODE  # on only for move mode (DRV-07.4)
    assert config["deviceId"] == device.ot_device == "pixel-de-ana"
    assert (
        tokens.matches(config["password"], device.secret_hash)
        and config["password"] not in device.secret_hash
    )
    assert config["password"] not in client.get("/telefonos/").content.decode()


def test_device_revoke(client, ana, phone):
    client.force_login(ana)
    client.post(f"/telefonos/{phone[0].id}/revocar/")
    assert Device.objects.get().revoked_at is not None


def test_DEV_05_1_only_an_own_revoked_phone_without_data_can_be_deleted(client, ana, beto):
    empty = Device.objects.create(subject=ana.subject, label="vacío", ot_device="e", secret_hash="x")
    client.force_login(ana)
    assert client.post(f"/telefonos/{empty.id}/eliminar/").status_code == 404  # not revoked yet
    Device.objects.filter(pk=empty.pk).update(revoked_at=timezone.now())
    client.force_login(beto)
    assert client.post(f"/telefonos/{empty.id}/eliminar/").status_code == 404  # not beto's
    client.force_login(ana)
    client.post(f"/telefonos/{empty.id}/eliminar/")
    assert not Device.objects.filter(pk=empty.pk).exists()


def test_DEV_05_2_a_revoked_phone_with_points_stays_with_its_points(client, ana):
    device = Device.objects.create(
        subject=ana.subject, label="viejo", ot_device="v", secret_hash="x", revoked_at=timezone.now()
    )
    Point.objects.create(
        subject=ana.subject, device=device, recorded_at=timezone.now(), lat=9.955, lon=-84.09
    )
    client.force_login(ana)
    page = client.get("/telefonos/").content.decode()
    assert "Tiene 1 punto" in page and f"/telefonos/{device.id}/eliminar/" not in page
    r = client.post(f"/telefonos/{device.id}/eliminar/", follow=True)
    assert "borraría su historial" in r.content.decode()
    assert Device.objects.filter(pk=device.pk).exists() and Point.objects.filter(device=device).count() == 1


def test_profile_validates_phone(client, ana):
    client.force_login(ana)
    client.post("/perfil/", {"display_name": "Ana M", "phone": "8888", "whatsapp": "on"})
    assert User.objects.get(pk=ana.pk).phone == "+50688887777"
    client.post(
        "/perfil/",
        {"display_name": "Ana M", "phone": "+506 8888 1111", "whatsapp": "on", "drive_role": "passenger"},
    )
    ana.refresh_from_db()
    assert ana.phone == "+50688881111" and ana.subject.name == "Ana M"
    assert ana.drive_role == "passenger"  # DRV-04.3


PROFILE = {"display_name": "Ana", "phone": "+50688887777", "drive_role": "driver"}


def test_ACC_07_1_dark_theme_switch_dresses_every_page(client, ana):
    client.force_login(ana)
    assert 'class="dark"' not in client.get("/").content.decode()
    r = client.post("/perfil/", {**PROFILE, "dark_theme": "on"})
    assert r.cookies["theme"].value == "dark"
    for path in ("/", "/historial/", "/perfil/"):
        assert '<html lang="es" class="dark"' in client.get(path).content.decode()
    assert 'name="dark_theme" checked' in client.get("/perfil/").content.decode().replace(
        ' id="id_dark_theme"', ""
    )


def test_ACC_07_2_the_choice_lives_in_the_browser_not_the_account(client, ana):
    client.force_login(ana)
    client.post("/perfil/", PROFILE)  # same profile first, so only the switch differs below
    before = User.objects.filter(pk=ana.pk).values().get()
    client.post("/perfil/", {**PROFILE, "dark_theme": "on"})
    after = User.objects.filter(pk=ana.pk).values().get()
    assert {k: v for k, v in after.items() if before[k] != v} == {}  # nothing stored on the account
    r = client.post("/perfil/", PROFILE)  # switch off
    assert r.cookies["theme"].value == "" and 'class="dark"' not in client.get("/").content.decode()


def test_ACC_07_3_the_24_hour_clock_switch_changes_server_and_page_times(client, ana, beto):
    tomorrow = timezone.localdate() + timezone.timedelta(days=1)  # an ended share leaves the page
    t = timezone.make_aware(timezone.datetime(tomorrow.year, tomorrow.month, tomorrow.day, 14, 5))
    s = share(ana.subject, beto, live=True)
    Share.objects.filter(pk=s.pk).update(ends_at=t)
    client.force_login(ana)
    page = client.get("/compartir/").content.decode()
    assert 'data-clock="12"' in page and "2:05 p" in page
    r = client.post("/perfil/", {**PROFILE, "clock_24": "on"})
    assert r.cookies["clock"].value == "24"
    page = client.get("/compartir/").content.decode()
    assert 'data-clock="24"' in page and "14:05" in page


def test_API_01_token_flow(client, ana):
    client.force_login(ana)
    html = client.post("/tokens/", {"name": "Home Assistant"}).content.decode()
    raw = html.split('readonly rows="2">')[1].split("<")[0]
    token = ApiToken.objects.get()
    assert token.hash == tokens.digest(raw) and raw not in token.hash
    client.logout()
    r = client.get("/api/v1/subjects", HTTP_AUTHORIZATION=f"Bearer {raw}")
    assert r.json()["subjects"][0]["name"] == "Ana"
    client.force_login(ana)
    client.post(f"/tokens/{token.id}/revocar/")
    client.logout()
    assert client.get("/api/v1/subjects", HTTP_AUTHORIZATION=f"Bearer {raw}").status_code == 401


def test_ADR_008_tiles_missing_file_is_404_and_ranges_work(client, ana, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    client.force_login(ana)
    assert client.get("/web/map.pmtiles").status_code == 404
    (tmp_path / "map.pmtiles").write_bytes(bytes(range(256)) * 4)
    r = client.get("/web/map.pmtiles", HTTP_RANGE="bytes=10-19")
    assert r.status_code == 206 and r.content == bytes(range(10, 20))
    assert r["Content-Range"] == "bytes 10-19/1024"
    assert client.get("/web/map.pmtiles", HTTP_RANGE="bytes=5000-").status_code == 416


def test_ACC_01_1_login_rate_limit(client, ana):
    from django.core.cache import cache

    cache.clear()
    for _ in range(10):
        assert client.post("/entrar/", {"username": "ana", "password": "mal"}).status_code == 200
    assert client.post("/entrar/", {"username": "ana", "password": "clave-larga-123"}).status_code == 429
    cache.clear()
    assert client.post("/entrar/", {"username": "ana", "password": "clave-larga-123"}).status_code == 302


def test_csp_header_blocks_outside_hosts(client, db):
    csp = client.get("/entrar/")["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "connect-src 'self'" in csp and "http" not in csp


def test_places_page_json_uses_dots_in_spanish_locale(client, ana):
    place(ana, name='Casa "vieja"', lat=9.9562, lon=-84.09)
    client.force_login(ana)
    html = client.get("/lugares/").content.decode()
    raw = html.split('data-place="')[1].split('"')[0]
    import html as h

    data = json.loads(h.unescape(raw))
    assert data["lat"] == 9.9562 and data["name"] == 'Casa "vieja"'


def test_OPS_04_1_metrics_need_a_staff_token_and_show_totals(client, ana, post, settings, tmp_path):
    from tests.conftest import location

    settings.DATA_DIR = tmp_path
    post(location(9.955, -84.09))
    ApiToken.objects.create(owner=ana, name="g", prefix="m", hash=tokens.digest("metrics-token"))
    auth = {"HTTP_AUTHORIZATION": "Bearer metrics-token"}
    assert client.get("/metrics", **auth).status_code == 401  # not staff
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    body = client.get("/metrics", **auth).content.decode()
    assert "dondi_points_last_hour 1\n" in body and "dondi_backup_age_seconds -1\n" in body
    assert "9.955" not in body


# ---- pilot requests (2026-12-05) --------------------------------------------------------------------------


def _points(subject, *coords, start=None):
    device = Device.objects.filter(subject=subject).first() or Device.objects.create(
        subject=subject, label="p", ot_device=f"p{subject.id}", secret_hash="x"
    )
    start = start or timezone.now().replace(microsecond=0) - timezone.timedelta(hours=1)
    out = []
    for i, (lat, lon) in enumerate(coords):
        out.append(
            Point.objects.create(
                subject=subject,
                device=device,
                recorded_at=start + timezone.timedelta(minutes=i),
                lat=lat,
                lon=lon,
            )
        )
    Subject.objects.filter(pk=subject.pk).update(latest_point=out[-1])
    return out


def _route(client, subject):
    # From yesterday: the points are hours old, so just after midnight they are on yesterday's date.
    today = timezone.localdate()
    since = (today - timezone.timedelta(days=1)).isoformat()
    return client.get(f"/web/route.json?subject={subject.id}&from={since}&to={today.isoformat()}").json()


def test_DAT_06_1_hidden_point_leaves_route_heatmap_and_latest(client, ana):
    a, b, c = _points(ana.subject, (9.955, -84.09), (9.965, -84.04), (9.956, -84.09))
    client.force_login(ana)
    assert client.post(f"/historial/punto/{c.id}/hide/").json() == {"ok": True, "hidden": True}
    data = _route(client, ana.subject)
    assert [p["id"] for p in data["properties"]["points"]] == [a.id, b.id]
    assert data["properties"]["hidden"][0]["id"] == c.id
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point_id == b.id
    assert Point.objects.filter(pk=c.id).exists()  # nothing deleted


def test_DAT_06_2_owner_shows_it_again_and_sharers_cannot_hide(client, ana, beto):
    (a,) = _points(ana.subject, (9.955, -84.09))
    client.force_login(ana)
    client.post(f"/historial/punto/{a.id}/hide/")
    client.post(f"/historial/punto/{a.id}/show/")
    assert Point.objects.get(pk=a.id).flags == 0
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point_id == a.id
    share(ana.subject, beto, live=True, history=True)
    client.force_login(beto)
    assert client.post(f"/historial/punto/{a.id}/hide/").status_code == 404
    assert _route(client, ana.subject)["properties"]["hidden"] == []  # sharers do not see the hidden list


def test_LOC_04_1_heat_weight_is_time_spent_capped_at_15_min(client, ana):
    start = timezone.now().replace(microsecond=0) - timezone.timedelta(hours=3)
    device = Device.objects.create(subject=ana.subject, label="p", ot_device="p", secret_hash="x")
    for minutes in (0, 5, 65):
        Point.objects.create(
            subject=ana.subject,
            device=device,
            recorded_at=start + timezone.timedelta(minutes=minutes),
            lat=9.955,
            lon=-84.09,
        )
    client.force_login(ana)
    weights = [p["w"] for p in _route(client, ana.subject)["properties"]["points"]]
    assert weights == [round(300 / 900, 3), 1.0, round(60 / 900, 3)]


def test_ACC_06_1_admin_makes_a_user_with_a_one_time_password(client, ana):
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    client.force_login(ana)
    html = client.post("/personas/", {"username": "carla", "display_name": "Carla"}).content.decode()
    assert "Cuenta creada" in html
    password = html.split('<code class="big">')[1].split("</code>")[0]
    carla = User.objects.get(username="carla")
    assert carla.check_password(password) and carla.subject.name == "Carla"
    assert password not in client.get("/personas/").content.decode()


def test_ACC_06_2_admin_makes_a_phone_for_another_user(client, ana, beto):
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    client.force_login(ana)
    html = client.post(f"/personas/{beto.id}/telefono/", {"label": "Tel de Beto"}).content.decode()
    config = json.loads(base64.b64decode(html.split('href="owntracks:///config?inline=')[1].split('"')[0]))
    device = Device.objects.get(label="Tel de Beto")
    assert device.subject == beto.subject and config["username"] == "beto" and config["tid"] == "BE"


def test_ACC_06_3_admin_moves_an_own_phone_with_its_points(client, ana, beto):
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    pts = _points(ana.subject, (9.955, -84.09), (9.956, -84.09))
    device = pts[0].device
    client.force_login(ana)
    client.post(f"/personas/mover/{device.id}/", {"to_user": beto.id})
    device.refresh_from_db()
    assert device.subject == beto.subject and device.revoked_at is not None
    assert set(Point.objects.filter(device=device).values_list("subject_id", flat=True)) == {beto.subject.id}
    ana.subject.refresh_from_db()
    beto.subject.refresh_from_db()
    assert ana.subject.latest_point_id is None and beto.subject.latest_point_id == pts[-1].id


def test_ACC_06_3_admin_cannot_move_another_users_phone(client, ana, beto):
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    (p,) = _points(beto.subject, (9.955, -84.09))
    client.force_login(ana)
    assert client.post(f"/personas/mover/{p.device.id}/", {"to_user": ana.id}).status_code == 404
    assert Point.objects.get(pk=p.id).subject == beto.subject


def test_ACC_06_4_people_page_is_staff_only_and_shows_no_locations(client, ana, beto):
    _points(beto.subject, (9.95623, -84.09123))
    client.force_login(beto)
    assert client.get("/personas/").status_code == 404
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    client.force_login(ana)
    html = client.get("/personas/").content.decode()
    assert "beto" in html and "9.956" not in html and "9,956" not in html


def test_ACC_06_5_admin_reset_shows_once_and_the_person_sees_it(client, ana, beto):
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    client.force_login(ana)
    html = client.post(f"/personas/{beto.id}/clave/").content.decode()
    password = html.split('<code class="big">')[1].split("</code>")[0]
    beto.refresh_from_db()
    assert beto.check_password(password) and not beto.check_password("clave-larga-123")
    client.force_login(beto)
    assert "le cambió la contraseña" in client.get("/lecturas/").content.decode()
    client.force_login(beto)
    r = client.post(
        "/perfil/clave/",
        {
            "old_password": password,
            "new_password1": "otra-clave-larga-9",
            "new_password2": "otra-clave-larga-9",
        },
    )
    assert r.status_code == 302
    beto.refresh_from_db()
    assert beto.check_password("otra-clave-larga-9")


def test_ACC_06_5_reset_is_staff_only(client, ana, beto):
    client.force_login(beto)
    assert client.post(f"/personas/{ana.id}/clave/").status_code == 404
    ana.refresh_from_db()
    assert ana.check_password("clave-larga-123")


def test_P_5_family_pages_show_no_english_hints(client, ana):
    client.force_login(ana)
    for path in ["/perfil/", "/alertas/", "/compartir/", "/telefonos/"]:
        body = client.get(path).content.decode()
        for english in ["Select an option", "for example", "Personal ntfy topic"]:
            assert english not in body, (path, english)


def test_DEV_04_1_the_owner_renames_a_phone_and_it_keeps_posting(client, post, phone, ana):
    device, _ = phone
    client.force_login(ana)
    client.post(f"/telefonos/{device.id}/nombre/", {"label": "  Teléfono viejo  "})
    device.refresh_from_db()
    assert device.label == "Teléfono viejo" and device.ot_device == "phone"
    assert post(location(9.955, -84.09)).status_code == 200  # same OwnTracks ID: no new QR needed
    client.post(f"/telefonos/{device.id}/nombre/", {"label": ""})
    device.refresh_from_db()
    assert device.label == "Teléfono viejo"


def test_LOC_03_1_a_range_without_points_gives_an_empty_route(client, ana):
    client.force_login(ana)
    r = client.get(f"/web/route.json?subject={ana.subject.id}&from=2001-01-01&to=2001-01-02")
    assert r.status_code == 200 and r.json()["properties"]["points"] == []
