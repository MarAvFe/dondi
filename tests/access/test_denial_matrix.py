"""C-1 / CTL-01.3: every URL route is in this matrix; without a share, no route shows another person's data."""

import pytest
from django.contrib import admin
from django.urls import get_resolver
from django.utils import timezone

from tests.conftest import place, share
from tracker import tokens
from tracker.models import ApiToken, Device, Point, ReadLog, Ride, Rule, Share, Subject, User

SECRET_LAT = 9.956234  # Ana's point; must never appear in a stranger's response
MARKERS = ["9.956234", "-84.091234", "LugarDeAna", "TelefonoDeAna", "TokenDeAna", "Ana llegó"]


@pytest.fixture
def world(ana, make_user):
    carla = make_user("carla")
    device = Device.objects.create(subject=ana.subject, label="TelefonoDeAna", ot_device="p", secret_hash="x")
    p = Point.objects.create(
        subject=ana.subject, device=device, recorded_at=timezone.now(), lat=SECRET_LAT, lon=-84.091234
    )
    Subject.objects.filter(pk=ana.subject.pk).update(latest_point=p)
    home = place(ana, name="LugarDeAna")
    s = share(ana.subject, carla, live=True, history=True, alerts=True)
    rule = Rule.objects.create(receiver=ana, subject=ana.subject, kind=Rule.ARRIVE, place=home)
    token = ApiToken.objects.create(owner=ana, name="TokenDeAna", prefix="abcd", hash=tokens.digest("t"))
    ReadLog.objects.create(
        reader=carla, subject=ana.subject, scope="live", first_at=timezone.now(), last_at=timezone.now()
    )
    ride = Ride.objects.create(
        subject=ana.subject,
        started_at=timezone.now(),
        ended_at=timezone.now(),
        distance_m=900,
        auto_type="drive",
    )
    return {
        "ride": ride,
        "ana": ana,
        "subject": ana.subject,
        "device": device,
        "place": home,
        "share": s,
        "rule": rule,
        "token": token,
        "point": p,
        "carla": carla,
    }


# route name -> (method, path builder). A new route without a row here fails test_every_route_is_in_the_matrix.
MATRIX = {
    "healthz": ("get", lambda w: "/healthz"),
    "pub": ("post", lambda w: "/pub"),
    "login": ("get", lambda w: "/entrar/"),
    "logout": ("skip", None),  # ends the stranger's own session; holds no data
    "map": ("get", lambda w: "/"),
    "state_json": ("get", lambda w: "/web/state.json"),
    "route_json": (
        "get",
        lambda w: f"/web/route.json?subject={w['subject'].id}&from=2000-01-01&to=2100-01-01",
    ),
    "tiles": ("get", lambda w: "/web/map.pmtiles"),  # the base map is shared by design; holds no person data
    "request_location": ("post", lambda w: f"/pedir/{w['subject'].id}/"),
    "history": ("get", lambda w: "/historial/"),
    "shares": ("get", lambda w: "/compartir/"),
    "share_stop": ("post", lambda w: f"/compartir/{w['share'].id}/detener/"),
    "reads": ("get", lambda w: "/lecturas/"),
    "places": ("get", lambda w: "/lugares/"),
    "place_action": ("post", lambda w: f"/lugares/{w['place'].id}/delete/"),
    "alerts": ("get", lambda w: "/alertas/"),
    "rule_delete": ("post", lambda w: f"/alertas/reglas/{w['rule'].id}/borrar/"),
    "devices": ("get", lambda w: "/telefonos/"),
    "device_revoke": ("post", lambda w: f"/telefonos/{w['device'].id}/revocar/"),
    "device_delete": (
        "post",
        lambda w: f"/telefonos/{w['device'].id}/eliminar/",
    ),  # DEV-05: own revoked phones only
    "profile": ("get", lambda w: "/perfil/"),
    "api_tokens": ("get", lambda w: "/tokens/"),
    "api_token_revoke": ("post", lambda w: f"/tokens/{w['token'].id}/revocar/"),
    "api_subjects": ("get", lambda w: "/api/v1/subjects"),
    "api_latest": ("get", lambda w: f"/api/v1/subjects/{w['subject'].id}/latest"),
    "metrics": ("get", lambda w: "/metrics"),  # totals only; needs a staff token
    "point_action": ("post", lambda w: f"/historial/punto/{w['point'].id}/hide/"),
    "ride_type": ("post", lambda w: f"/historial/recorrido/{w['ride'].id}/tipo/"),
    "device_rename": ("post", lambda w: f"/telefonos/{w['device'].id}/nombre/"),
    "device_move_settings": ("post", lambda w: f"/telefonos/{w['device'].id}/movimiento/"),
    "people": ("get", lambda w: "/personas/"),  # staff only; names and phone counts, never locations
    # Staff may make a phone FOR Ana (ACC-06.2): it can send points as Ana, never read hers. Strangers get 404.
    "people_device": ("post", lambda w: f"/personas/{w['ana'].id}/telefono/"),
    "device_move": ("post", lambda w: f"/personas/mover/{w['device'].id}/"),  # only own phones move
    # Staff may reset Ana's password (ACC-06.5); the page shows a password, never data, and Ana's read log records it.
    "people_password": ("post", lambda w: f"/personas/{w['ana'].id}/clave/"),
    "password_change": ("get", lambda w: "/perfil/clave/"),  # the requester's own password form
}


# Form data for POST rows, given the world and the requesting user. Without it a row can 404 on a missing field
# before it reaches the access check it means to test.
POST_DATA = {
    # The attack: move Ana's phone (and history) to a third account the requester controls, then log in as it.
    "device_move": lambda w, me: {"to_user": w["carla"].id},
    "people_device": lambda w, me: {"label": "x"},
    "ride_type": lambda w, me: {"type": "bicycle"},
    "device_rename": lambda w, me: {"label": "Robado"},
    "device_move_settings": lambda w, me: {"move_interval_s": "5"},  # auto_move absent = switch it off
}


def all_route_names(resolver=None, prefix=""):
    resolver = resolver or get_resolver()
    for p in resolver.url_patterns:
        if hasattr(p, "url_patterns"):
            if str(p.pattern) == "admin/":
                yield "admin"  # checked in its own tests below
                continue
            yield from all_route_names(p, prefix + str(p.pattern))
        else:
            yield p.name


def test_C_1_every_route_is_in_the_matrix():
    missing = set(all_route_names()) - set(MATRIX) - {"admin"}
    assert not missing, f"add these routes to the denial matrix: {missing}"


def assert_nothing_of_ana(response):
    body = response.content.decode(errors="replace")
    leaked = [m for m in MARKERS if m in body]
    assert not leaked, f"{response.request['PATH_INFO']} leaked {leaked}"


def unchanged(world):
    w = world
    assert Share.objects.get(pk=w["share"].pk).revoked_at is None
    assert Device.objects.get(pk=w["device"].pk).revoked_at is None
    assert ApiToken.objects.get(pk=w["token"].pk).revoked_at is None
    assert Rule.objects.filter(pk=w["rule"].pk).exists()
    assert w["place"].__class__.objects.filter(pk=w["place"].pk).exists()
    assert not w["device"].commands.exists()
    assert Point.objects.get(pk=w["point"].pk).flags == 0  # not hidden by a stranger
    assert Device.objects.get(pk=w["device"].pk).subject_id == w["subject"].id  # not moved away
    assert Ride.objects.get(pk=w["ride"].pk).user_type == ""  # type not changed by a stranger
    d = Device.objects.get(pk=w["device"].pk)
    assert d.label == "TelefonoDeAna"  # not renamed by a stranger
    assert d.auto_move and d.move_interval_s is None  # move mode settings not changed by a stranger


@pytest.mark.parametrize("superuser", [False, True], ids=["stranger", "admin-no-bypass"])
@pytest.mark.parametrize("name", sorted(MATRIX))
def test_C_1_stranger_gets_nothing(client, world, beto, name, superuser):
    if superuser:
        User.objects.filter(pk=beto.pk).update(is_superuser=True, is_staff=True)
    method, path = MATRIX[name]
    if method == "skip":
        return
    client.force_login(beto)
    data = POST_DATA[name](world, beto) if name in POST_DATA else None
    response = getattr(client, method)(path(world), data) if data else getattr(client, method)(path(world))
    assert response.status_code in (200, 302, 401, 403, 404, 405), response.status_code
    assert_nothing_of_ana(response)
    unchanged(world)


def test_C_1_api_token_of_a_stranger_sees_nothing(client, world, beto):
    ApiToken.objects.create(owner=beto, name="b", prefix="zz", hash=tokens.digest("beto-token"))
    auth = {"HTTP_AUTHORIZATION": "Bearer beto-token"}
    assert_nothing_of_ana(client.get("/api/v1/subjects", **auth))
    assert client.get(f"/api/v1/subjects/{world['subject'].id}/latest", **auth).status_code == 404
    assert (
        client.get("/api/v1/subjects/999999/latest", **auth).status_code == 404
    )  # same answer: no ID probing


def test_C_1_anonymous_gets_nothing(client, world):
    for method, path in MATRIX.values():
        if method == "skip":
            continue
        response = getattr(client, method)(path(world))
        assert_nothing_of_ana(response)
    unchanged(world)


def test_C_1_ended_and_stopped_shares_give_nothing(client, world, beto):
    s = share(world["subject"], beto, live=True, history=True)
    client.force_login(beto)
    assert "9.956234" in client.get("/web/state.json").content.decode()
    Share.objects.filter(pk=s.pk).update(ends_at=timezone.now())
    assert_nothing_of_ana(client.get("/web/state.json"))
    Share.objects.filter(pk=s.pk).update(ends_at=None, revoked_at=timezone.now())
    assert_nothing_of_ana(client.get("/web/state.json"))


def test_CTL_01_scopes_are_separate(client, world, beto):
    share(world["subject"], beto, live=False, history=False, alerts=True)
    client.force_login(beto)
    assert_nothing_of_ana(client.get("/web/state.json"))
    assert client.get(MATRIX["route_json"][1](world)).status_code == 404


def test_C_1_admin_has_no_location_models():
    registered = {m.__name__ for m in admin.site._registry}
    assert registered <= {"User", "Subject", "Device", "Group"}, registered


def test_C_1_admin_pages_show_no_coordinates(client, world, beto):
    User.objects.filter(pk=beto.pk).update(is_superuser=True, is_staff=True)
    client.force_login(beto)
    for path in ["/admin/", "/admin/tracker/subject/", f"/admin/tracker/subject/{world['subject'].id}/change/",
                 "/admin/tracker/device/", f"/admin/tracker/device/{world['device'].id}/change/"]:  # fmt: skip
        response = client.get(path)
        assert response.status_code == 200, path
        assert "9.956234" not in response.content.decode(), path
