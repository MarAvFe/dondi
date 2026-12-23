"""Rides that start and end by themselves, with a type from the average moving speed (DRV-08, DRV-04)."""

from datetime import UTC, datetime

import pytest
from django.core.management import call_command

from tests.conftest import share
from tracker import rides
from tracker.models import Point, Ride
from tracker.rides import Pt, segment

LAT, LON = 9.955, -84.09  # fake area (C-11)
M_PER_DEG_LON = 109_600  # at this latitude


def path(*legs, every=10, t0=1_800_000_000, lon0=LON):
    """Points from legs of (seconds, km/h) going east; km/h 0 is a stop."""
    pts, t, lon = [], t0, lon0
    for seconds, kmh in legs:
        for _ in range(int(seconds // every)):
            pts.append(Pt(t, LAT, lon, kmh))
            t += every
            lon += kmh / 3.6 * every / M_PER_DEG_LON
    pts.append(Pt(t, LAT, lon, 0))
    return pts


def test_DRV_08_1_a_still_phone_makes_no_ride():
    assert segment(path((3600, 0))) == []


def test_DRV_08_1_a_run_starts_and_ends_by_itself_and_is_on_foot():
    pts = path((600, 0), (900, 10), (600, 0))
    [ride] = segment(pts)
    assert ride.end_i is not None
    assert abs(ride.start_t - pts[0].t - 600) <= 10  # left after 10 min still
    assert abs(ride.end_t - pts[0].t - 1500) <= 20  # B is the first point of the stop after
    assert ride.distance_m == pytest.approx(2500, rel=0.02)
    assert ride.avg_moving_kmh == pytest.approx(10, rel=0.02)
    assert ride.auto_type == rides.ON_FOOT


@pytest.mark.parametrize(
    ("kmh", "kind"), [(5, "on_foot"), (11.5, "on_foot"), (12.5, "unknown"), (40, "drive")]
)
def test_DRV_04_2_type_from_the_average_moving_speed(kmh, kind):
    [ride] = segment(path((600, 0), (1200, kmh), (600, 0)))
    assert ride.auto_type == kind


def test_DRV_04_2_limits_are_12_and_21_kmh():
    assert [rides.classify(v) for v in (11.99, 12, 20.99, 21, None)] == [
        "on_foot",
        "unknown",
        "unknown",
        "drive",
        "unknown",
    ]


def test_DRV_04_2_stops_shorter_than_the_breakpoint_do_not_lower_the_speed_or_end_the_ride():
    [ride] = segment(path((600, 0), (600, 40), (180, 0), (600, 40), (600, 0)))  # 3 min at a traffic light
    assert ride.avg_moving_kmh == pytest.approx(40, rel=0.02)
    assert ride.auto_type == rides.DRIVE


def test_DRV_08_2_a_stop_of_five_minutes_ends_the_ride():
    assert len(segment(path((600, 0), (600, 40), (330, 0), (600, 40), (600, 0)))) == 2


def test_DRV_08_3_gps_drift_out_of_the_circle_and_back_is_not_a_ride():
    pts = path((600, 0))
    far = Pt(pts[-1].t + 10, LAT, LON + 180 / M_PER_DEG_LON)  # one point 180 m away
    back = path((600, 0), t0=far.t + 10)
    assert segment([*pts, far, *back]) == []


def test_DRV_08_1_a_ride_without_a_stop_yet_stays_open():
    [ride] = segment(path((600, 0), (600, 30)))
    assert ride.end_i is None and ride.end_t is None


def test_DRV_08_2_a_silent_phone_ends_the_ride_at_its_last_point():
    first = path((600, 0), (600, 30))
    later = path((600, 30), t0=first[-1].t + 20 * 60)
    found = segment([*first, *later])
    assert found[0].end_t == first[-1].t


# ---- database ------------------------------------------------------------------------------------------------


def store(device, pts, flags=0):
    Point.objects.bulk_create(
        Point(
            subject=device.subject,
            device=device,
            recorded_at=datetime.fromtimestamp(p.t, tz=UTC),
            lat=p.lat,
            lon=p.lon,
            speed_kmh=p.speed_kmh,
            flags=flags,
        )
        for p in pts
    )


@pytest.fixture
def run(phone):
    device = phone[0]
    store(device, path((600, 0), (900, 10), (600, 0)))
    return device


def test_DRV_08_1_refresh_stores_the_ride(run):
    assert rides.refresh(run.subject) == 1
    ride = Ride.objects.get()
    assert ride.ended_at is not None and ride.ride_type() == "on_foot"


def test_DRV_04_4_a_type_the_user_set_survives_the_next_refresh(run):
    rides.refresh(run.subject)
    Ride.objects.update(user_type="bicycle")
    last = Point.objects.order_by("-recorded_at").first()
    store(
        run, path((600, 0), (600, 40), t0=last.recorded_at.timestamp() + 10, lon0=last.lon)
    )  # a second ride, still open
    rides.refresh(run.subject)
    rides.refresh(run.subject)
    assert [(r.user_type, r.ended_at is None) for r in Ride.objects.order_by("started_at")] == [
        ("bicycle", False),
        ("", True),
    ]


def test_DRV_04_3_a_drive_takes_the_type_from_the_profile(phone, ana):
    store(phone[0], path((600, 0), (900, 40), (600, 0)))
    rides.refresh(ana.subject)
    assert Ride.objects.get().ride_type() == "driver"
    ana.drive_role = "passenger"
    ana.save()
    assert Ride.objects.select_related("subject__user").get().ride_type() == "passenger"


def test_DRV_08_4_hidden_points_make_no_ride(phone):
    store(phone[0], path((600, 0)))
    store(phone[0], path((900, 10), t0=1_800_000_610), flags=Point.HIDDEN)
    rides.refresh(phone[0].subject)
    assert not Ride.objects.exists()


def test_DRV_08_1_the_worker_finds_rides(run):
    call_command("run_worker", once=True)
    assert Ride.objects.count() == 1


def route(client, subject):
    return client.get(f"/web/route.json?subject={subject.id}&from=2027-01-01&to=2027-01-31").json()[
        "properties"
    ]


def test_DRV_08_5_the_history_lists_rides_without_coordinates(client, run, ana, beto):
    rides.refresh(run.subject)
    share(ana.subject, beto, history=True)
    client.force_login(beto)
    props = route(client, ana.subject)
    [ride] = props["rides"]
    assert set(ride) == {"id", "from", "to", "km", "kmh", "type", "label"}
    assert ride["label"] == "A pie" and ride["km"] == 2.5
    assert props["ride_types"] == []  # only the owner may change the type


def test_DRV_04_4_the_owner_changes_the_type_after_the_ride(client, run, ana):
    rides.refresh(run.subject)
    ride = Ride.objects.get()
    client.force_login(ana)
    assert (
        client.post(f"/historial/recorrido/{ride.id}/tipo/", {"type": "bicycle"}).json()["label"]
        == "Bicicleta"
    )
    assert client.post(f"/historial/recorrido/{ride.id}/tipo/", {"type": "rocket"}).status_code == 404
    Ride.objects.update(ended_at=None)
    assert client.post(f"/historial/recorrido/{ride.id}/tipo/", {"type": "other"}).status_code == 404
    assert Ride.objects.get().user_type == "bicycle"


def test_DRV_04_4_a_history_share_cannot_change_the_type(client, run, ana, beto):
    rides.refresh(run.subject)
    share(ana.subject, beto, history=True)
    client.force_login(beto)
    ride = Ride.objects.get()
    assert client.post(f"/historial/recorrido/{ride.id}/tipo/", {"type": "bicycle"}).status_code == 404
    assert Ride.objects.get().user_type == ""
