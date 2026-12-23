"""Privacy zones (PRV-01): nothing inside is stored; the border stands in for it."""

import json
import time

import pytest
from django.utils import timezone

from tests.conftest import location, place, share
from tracker import domain
from tracker.models import Device, DeviceGap, IngestReject, Place, Point, Rule, TransitionEvent
from tracker.owntracks import device_places

CENTER = (9.9700, -84.0500)
NORTH = (9.9850, -84.0500)  # 1.7 km north, outside
EAST = (9.9700, -84.0350)  # 1.6 km east, outside
T0 = int(time.time()) - 3600


def zone(owner, **kw):
    return place(owner, name="Casa", lat=CENTER[0], lon=CENTER[1], radius_m=150, kind=Place.PRIVACY, **kw)


def dist_to_center(p):
    return domain.distance_m(p.lat, p.lon, *CENTER)


def test_PRV_01_2_a_point_inside_is_not_stored(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    post(location(*CENTER, tst=T0 + 60, acc=10))
    assert not Point.objects.filter(lat=CENTER[0], lon=CENTER[1]).exists()
    assert all(dist_to_center(p) > 140 for p in Point.objects.all())  # nothing stored near the inside point


def test_PRV_01_3_entering_stores_one_border_point_toward_the_last_stored_point(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    post(location(*CENTER, tst=T0 + 60))
    edge = Point.objects.get(flags=Point.PRIVACY_EDGE)
    assert abs(dist_to_center(edge) - 150) < 1
    assert edge.lat > CENTER[0] and abs(edge.lon - CENTER[1]) < 1e-5  # north: where the person came from
    assert edge.recorded_at.timestamp() == T0 + 60
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point_id == edge.id


def test_PRV_01_3_the_border_point_does_not_depend_on_where_inside_the_person_was(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    post(location(CENTER[0] - 0.0008, CENTER[1] + 0.0005, tst=T0 + 60))  # deep inside, south-east of center
    edge = Point.objects.get(flags=Point.PRIVACY_EDGE)
    assert edge.lat > CENTER[0] and abs(edge.lon - CENTER[1]) < 1e-5


def test_PRV_01_2_more_points_inside_add_nothing(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    for i in range(1, 6):
        post(location(CENTER[0] + i * 1e-5, CENTER[1], tst=T0 + i * 60))
    assert Point.objects.count() == 2  # the point outside and one border point


def test_PRV_01_4_leaving_stores_a_border_point_toward_the_first_point_outside_then_that_point(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    post(location(*CENTER, tst=T0 + 60))
    post(location(*EAST, tst=T0 + 600))
    points = list(Point.objects.order_by("recorded_at"))
    assert [bool(p.flags & Point.PRIVACY_EDGE) for p in points] == [False, True, True, False]
    leave = points[2]
    assert leave.recorded_at.timestamp() == T0 + 599
    assert abs(dist_to_center(leave) - 150) < 1 and leave.lon > CENTER[1]  # east: where the person went
    assert (points[3].lat, points[3].lon) == EAST
    assert not Device.objects.get().in_privacy_zone


def test_PRV_01_3_a_first_ever_point_inside_stores_nothing(post, ana):
    zone(ana)
    post(location(*CENTER, tst=T0))
    assert Point.objects.count() == 0
    assert Device.objects.get().in_privacy_zone


def test_PRV_01_5_accuracy_widens_the_zone(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    lat, lon = domain.border_point(*NORTH, center=CENTER, radius_m=150)
    near = lat + 60 / 111320  # 60 m outside
    post(location(near, lon, tst=T0 + 60, acc=80))  # the accuracy circle reaches into the zone
    assert Point.objects.filter(flags=Point.PRIVACY_EDGE).count() == 1
    post(location(NORTH[0], NORTH[1], tst=T0 + 120, acc=10))
    post(location(near, lon, tst=T0 + 180, acc=10))  # precise: outside
    assert Point.objects.filter(lat=near).exists()


def test_PRV_01_6_phones_do_not_receive_privacy_zones(ana):
    normal = place(ana, name="Escuela")
    zone(ana)
    device = Device.objects.create(subject=ana.subject, label="t", ot_device="t", secret_hash="x")
    assert list(device_places(device)) == [normal]


def test_PRV_01_6_a_rule_cannot_use_a_privacy_zone(ana):
    from tracker.views import RuleForm

    zone(ana)
    school = place(ana, name="Escuela")
    form = RuleForm(user=ana)
    assert list(form.fields["place"].queryset) == [school]


def test_PRV_01_7_a_transition_inside_a_zone_loses_its_coordinates(post, ana):
    zone(ana)
    post(
        {
            "_type": "transition",
            "tst": T0,
            "wtst": 1,
            "event": "enter",
            "lat": CENTER[0],
            "lon": CENTER[1],
            "acc": 10,
            "t": "c",
        }
    )
    ev = TransitionEvent.objects.get()
    assert ev.lat is None and ev.lon is None
    post(
        {
            "_type": "transition",
            "tst": T0 + 5,
            "wtst": 1,
            "event": "leave",
            "lat": NORTH[0],
            "lon": NORTH[1],
            "acc": 10,
            "t": "c",
        }
    )
    assert TransitionEvent.objects.order_by("-id").first().lat == NORTH[0]


def test_PRV_01_2_a_bad_message_inside_a_zone_is_not_kept_with_its_coordinates(post, ana):
    zone(ana)
    post({"_type": "location", "lat": CENTER[0], "lon": CENTER[1], "acc": 5})  # no tst: rejected
    rej = IngestReject.objects.get()
    assert str(CENTER[0]) not in rej.body and "privacy" in rej.body


def test_PRV_01_8_a_point_inside_keeps_the_phone_alive_and_closes_the_gap(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    device = Device.objects.get()
    gap = DeviceGap.objects.create(device=device, started_at=Point.objects.get().recorded_at)
    post(location(*CENTER, tst=T0 + 3000))
    device.refresh_from_db()
    gap.refresh_from_db()
    assert device.last_point_at.timestamp() == T0 + 3000 and gap.ended_at is not None


def test_PRV_01_10_the_zone_of_another_user_hides_nothing(post, ana, beto):
    zone(beto)
    post(location(*CENTER, tst=T0))
    assert Point.objects.filter(subject=ana.subject).count() == 1


def test_PRV_01_2_deleting_all_zones_ends_the_stay_without_a_border_point(post, ana):
    z = zone(ana)
    post(location(*NORTH, tst=T0))
    post(location(*CENTER, tst=T0 + 60))
    z.delete()
    post(location(*EAST, tst=T0 + 600))
    assert Point.objects.count() == 3  # north, the one border point from entering, east
    assert not Device.objects.get().in_privacy_zone


def test_PRV_01_3_a_repeated_message_adds_no_second_border_point(post, ana):
    zone(ana)
    post(location(*NORTH, tst=T0))
    msg = location(*CENTER, tst=T0 + 60)
    post(msg)
    post(msg)
    assert Point.objects.filter(flags=Point.PRIVACY_EDGE).count() == 1


def test_PRV_01_3_a_rule_evaluates_the_border_point_like_any_stored_point(post, ana):
    near = place(ana, name="Cerca", lat=NORTH[0], lon=NORTH[1], radius_m=300)
    rule = Rule.objects.create(receiver=ana, subject=ana.subject, kind=Rule.ARRIVE, place=near)
    zone(ana)
    post(location(*NORTH, tst=T0))
    post(location(*CENTER, tst=T0 + 60))
    rule.refresh_from_db()
    assert rule.last_point_at.timestamp() == T0 + 60  # the border point, not the hidden one, was evaluated


# ---- size cap, hiding stored points, the zone as heat (PRV-01.10, PRV-02, PRV-03) ------------------------

ZONE_FORM = {"name": "Casa", "kind": "privacy", "lat": CENTER[0], "lon": CENTER[1]}


def make_points(subject, *coords, flags=0, minutes_ago=60):
    device = Device.objects.filter(subject=subject).first() or Device.objects.create(
        subject=subject, label="p", ot_device="p", secret_hash="x"
    )
    start = timezone.now().replace(microsecond=0) - timezone.timedelta(minutes=minutes_ago)
    return [
        Point.objects.create(
            subject=subject,
            device=device,
            recorded_at=start + timezone.timedelta(minutes=i * 10),
            lat=lat,
            lon=lon,
            acc=10,
            flags=flags,
        )
        for i, (lat, lon) in enumerate(coords)
    ]


def route(client, subject):
    # From yesterday: the points are hours old, so just after midnight they are on yesterday's date.
    today = timezone.localdate()
    since = (today - timezone.timedelta(days=1)).isoformat()
    return client.get(f"/web/route.json?subject={subject.id}&from={since}&to={today.isoformat()}").json()[
        "properties"
    ]


def test_PRV_01_10_a_zone_over_400_m_is_refused(client, ana):
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 401})
    assert not Place.objects.exists()
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 400})
    assert Place.objects.get().radius_m == 400


def test_PRV_01_10_a_polygon_zone_is_measured_from_its_center(client, ana):
    client.force_login(ana)
    big = [[9.9670, -84.0530], [9.9670, -84.0470], [9.9730, -84.0470], [9.9730, -84.0530]]  # about 470 m
    client.post("/lugares/", {**ZONE_FORM, "polygon": json.dumps(big)})
    assert not Place.objects.exists()
    small = [[9.9696, -84.0504], [9.9696, -84.0496], [9.9704, -84.0496], [9.9704, -84.0504]]  # about 60 m
    client.post("/lugares/", {**ZONE_FORM, "polygon": json.dumps(small)})
    assert Place.objects.get().kind == Place.PRIVACY


def test_PRV_01_10_other_kinds_keep_their_size(client, ana):
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "kind": "home", "radius_m": 500})
    assert Place.objects.get().radius_m == 500


def test_PRV_02_1_making_a_zone_hides_stored_points_inside_from_others_and_deletes_none(client, ana, beto):
    outside, inside = make_points(ana.subject, NORTH, CENTER)
    share(ana.subject, beto, live=True, history=True)
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    assert Point.objects.count() == 2
    assert Point.objects.get(pk=inside.pk).flags & Point.PRIVACY_HIDDEN
    assert not Point.objects.get(pk=outside.pk).flags & Point.PRIVACY_HIDDEN
    client.force_login(beto)
    assert [p["id"] for p in route(client, ana.subject)["points"]] == [outside.pk]


def test_PRV_02_2_the_owner_still_sees_hidden_points_but_they_are_not_the_latest_location(client, ana):
    outside, inside = make_points(ana.subject, NORTH, CENTER)
    ana.subject.latest_point = inside
    ana.subject.save()
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    assert [p["id"] for p in route(client, ana.subject)["points"]] == [outside.pk, inside.pk]
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point_id == outside.pk


def test_PRV_02_3_deleting_the_zone_shows_the_points_again(client, ana):
    _, inside = make_points(ana.subject, NORTH, CENTER)
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    zone_id = Place.objects.get().pk
    client.post(f"/lugares/{zone_id}/delete/")
    assert Point.objects.get(pk=inside.pk).flags == 0
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point_id == inside.pk


def test_PRV_02_3_a_point_under_two_zones_stays_hidden_until_both_are_gone(client, ana):
    _, inside = make_points(ana.subject, NORTH, CENTER)
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    client.post("/lugares/", {**ZONE_FORM, "name": "Casa 2", "radius_m": 60})
    first, second = Place.objects.order_by("id")
    client.post(f"/lugares/{first.pk}/delete/")
    assert Point.objects.get(pk=inside.pk).flags & Point.PRIVACY_HIDDEN
    client.post(f"/lugares/{second.pk}/delete/")
    assert not Point.objects.get(pk=inside.pk).flags & Point.PRIVACY_HIDDEN


def test_PRV_02_4_a_border_point_is_never_hidden(client, ana):
    (edge,) = make_points(
        ana.subject, (CENTER[0] + 100 / 111320, CENTER[1]), flags=Point.PRIVACY_EDGE
    )  # on the border
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    assert not Point.objects.get(pk=edge.pk).flags & Point.PRIVACY_HIDDEN


def test_PRV_02_1_the_hide_flag_is_not_the_owner_hide_toggle(client, ana):
    _, inside = make_points(ana.subject, NORTH, CENTER)
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    client.post(f"/historial/punto/{inside.pk}/show/")  # the owner's "show point" must not undo a zone
    assert Point.objects.get(pk=inside.pk).flags & Point.PRIVACY_HIDDEN


def test_PRV_03_1_another_user_sees_the_zone_as_heat_without_points_inside(client, ana, beto):
    make_points(ana.subject, NORTH, CENTER, CENTER, CENTER)
    share(ana.subject, beto, live=True, history=True)
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    client.force_login(beto)
    props = route(client, ana.subject)
    assert len(props["points"]) == 1
    heat = props["zones"]
    assert len(heat) > 4 and sum(h["w"] for h in heat) > 0
    assert all(domain.distance_m(h["lat"], h["lon"], *CENTER) <= 100 for h in heat)
    assert len({h["w"] for h in heat}) == 1  # even over the whole zone: no hint of where inside


@pytest.mark.parametrize("summary", ["", "&summary=1"])
def test_PRV_02_1_LOC_03_8_the_summary_holds_back_the_same_points_as_the_route(client, ana, beto, summary):
    outside, inside = make_points(ana.subject, NORTH, CENTER)
    share(ana.subject, beto, live=True, history=True)
    Point.objects.filter(pk=inside.pk).update(flags=Point.PRIVACY_HIDDEN)
    client.force_login(beto)
    since = (timezone.localdate() - timezone.timedelta(days=1)).isoformat()
    url = f"/web/route.json?subject={ana.subject.id}&from={since}&to={timezone.localdate().isoformat()}{summary}"
    assert [p["id"] for p in client.get(url).json()["properties"]["points"]] == [outside.pk]


def test_PRV_03_2_the_heat_is_the_time_spent_inside(client, ana, beto):
    # three hidden points, each standing for 10 min, then the last one for 60 s
    make_points(ana.subject, NORTH, CENTER, CENTER, CENTER)
    share(ana.subject, beto, live=True, history=True)
    client.force_login(ana)
    client.post("/lugares/", {**ZONE_FORM, "radius_m": 100})
    client.force_login(beto)
    total = sum(h["w"] for h in route(client, ana.subject)["zones"])
    assert abs(total - (10 * 60 / 900 * 2 + 60 / 900)) < 0.1


def test_PRV_03_3_the_time_between_entry_and_exit_border_points_is_zone_heat_for_everyone(client, ana, beto):
    now = timezone.now().replace(microsecond=0)
    area = {"center": CENTER, "radius_m": 100}
    Place.objects.create(
        owner=ana,
        name="Casa",
        kind=Place.PRIVACY,
        lat=CENTER[0],
        lon=CENTER[1],
        radius_m=100,
        ot_tst=1700009999,
    )
    device = Device.objects.create(subject=ana.subject, label="p", ot_device="p", secret_hash="x")
    entry = domain.border_point(*NORTH, **area)
    for minutes, (lat, lon), flags in [
        (180, NORTH, 0), (170, entry, Point.PRIVACY_EDGE), (10, entry, Point.PRIVACY_EDGE), (9, NORTH, 0)
    ]:  # fmt: skip
        Point.objects.create(subject=ana.subject, device=device, recorded_at=now - timezone.timedelta(minutes=minutes),
                             lat=lat, lon=lon, flags=flags)  # fmt: skip
    share(ana.subject, beto, live=True, history=True)
    for user in (ana, beto):
        client.force_login(user)
        props = route(client, ana.subject)
        total = sum(h["w"] for h in props["zones"])
        assert abs(total - 160 * 60 / 900) < 0.5  # 160 min inside, far more than the 15 min cap on one point
        assert all(
            p["w"] == 0
            for p in props["points"]
            if abs(p["lat"] - entry[0]) < 1e-9
            and p["tst"] == int((now - timezone.timedelta(minutes=170)).timestamp())
        )


def test_PRV_03_4_a_zone_is_not_in_the_live_places_of_another_user(client, ana, beto):
    zone(ana)
    share(ana.subject, beto, live=True, history=True)
    client.force_login(beto)
    assert client.get("/web/state.json").json()["places"] == []
