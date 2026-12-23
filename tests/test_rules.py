"""Rules, alerts, gaps and push delivery (LOC-05, LOC-07, DEV-02, DEV-03, ADR-007)."""

import time
from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone

from tests.conftest import location, place, share
from tracker import delivery, rules
from tracker.models import Alert, Device, DeviceGap, Rule

SCHOOL = (9.9700, -84.0500)
AWAY = (9.9550, -84.0900)


@pytest.fixture
def watcher(beto, ana):
    """Beto watches Ana arrive at school, with Ana's alerts share."""
    school = place(beto)
    share(ana.subject, beto, live=False, alerts=True)
    return Rule.objects.create(receiver=beto, subject=ana.subject, kind=Rule.ARRIVE, place=school)


def ride_to_school(post, accuracy=10, back=0):
    now = time.time() - back
    post(location(*AWAY, tst=now - 300, acc=accuracy))
    post(location(*SCHOOL, tst=now - 120, acc=accuracy))
    post(location(*SCHOOL, tst=now - 60, acc=accuracy))


def test_LOC_05_1_arrive_alert_names_the_place_not_coordinates(post, watcher):
    ride_to_school(post)
    alert = Alert.objects.get()
    assert alert.text == "Ana llegó a Escuela" and alert.receiver == watcher.receiver
    assert "9.9" not in alert.text


def test_LOC_05_2_one_alert_per_arrival(post, watcher):
    ride_to_school(post)
    post(location(*SCHOOL, acc=10))
    assert Alert.objects.count() == 1


def test_LOC_05_2_inaccurate_points_need_two_inside(post, watcher):
    now = time.time()
    post(location(*AWAY, tst=now - 300, acc=10))
    post(location(*SCHOOL, tst=now - 120, acc=90))
    assert Alert.objects.count() == 0
    post(location(*SCHOOL, tst=now - 60, acc=90))
    assert Alert.objects.count() == 1


def test_CTL_01_no_alert_without_an_alerts_share(post, beto, ana):
    Rule.objects.create(receiver=beto, subject=ana.subject, kind=Rule.ARRIVE, place=place(beto))
    ride_to_school(post)
    assert Alert.objects.count() == 0


def test_CTL_03_stopped_share_stops_alerts_at_fire_time(post, watcher, ana):
    ana.subject.shares.update(revoked_at=timezone.now())
    ride_to_school(post)
    assert Alert.objects.count() == 0


def test_DAT_02_late_points_move_state_but_stay_silent(post, watcher):
    now = time.time()
    post(location(*AWAY, tst=now - 7200))
    post(location(*SCHOOL, tst=now - 7100))
    post(location(*SCHOOL, tst=now - 7000))
    watcher.refresh_from_db()
    assert watcher.state == "inside" and Alert.objects.count() == 0


def test_LOC_07_outside_rule_honours_active_hours(post, beto, ana):
    share(ana.subject, beto, alerts=True)
    zone = place(beto, name="Barrio", lat=SCHOOL[0], lon=SCHOOL[1], radius_m=300)
    local = timezone.localtime()
    never = {"days": [(local.weekday() + 1) % 7]}  # tomorrow only
    Rule.objects.create(receiver=beto, subject=ana.subject, kind=Rule.OUTSIDE, place=zone, params=never)
    now = time.time()
    for i, pos in enumerate([SCHOOL, AWAY, AWAY]):
        post(location(*pos, tst=now - 300 + i * 60))
    assert Alert.objects.count() == 0
    Rule.objects.update(params={}, state="inside", pending=0, last_point_at=None)
    for i, pos in enumerate([AWAY, AWAY]):
        post(location(*pos, tst=now - 100 + i * 30))
    assert Alert.objects.get().text == "Ana salió de la zona segura Barrio"


def test_DEV_02_battery_alert_fires_once_and_re_arms(post, beto, ana):
    share(ana.subject, beto, alerts=True)
    Rule.objects.create(receiver=beto, subject=ana.subject, kind=Rule.BATTERY)
    now = time.time()
    post(location(*AWAY, tst=now - 400, batt=40, bs=1))
    post(location(*AWAY, tst=now - 300, batt=12, bs=1))
    post(location(*AWAY, tst=now - 200, batt=10, bs=1))
    assert Alert.objects.get().text == "Batería baja de Ana: 12 %"
    post(location(*AWAY, tst=now - 100, batt=11, bs=2))  # charging re-arms
    post(location(*AWAY, tst=now - 50, batt=9, bs=1))
    assert Alert.objects.count() == 2


def test_ADR_007_in_app_alert_goes_to_the_receivers_phone_once(post, watcher, beto, client):
    from tests.conftest import headers
    from tracker import tokens

    ride_to_school(post)
    secret = tokens.new_secret()
    Device.objects.create(subject=beto.subject, label="b", ot_device="b", secret_hash=tokens.digest(secret))
    body = b'{"_type":"lwt","tst":1}'
    out = client.post("/pub", body, content_type="application/json", **headers("beto", secret, "b")).json()
    transition = next(m for m in out if m["_type"] == "transition")
    assert transition["event"] == "enter" and transition["desc"] == "Escuela"
    again = client.post("/pub", body, content_type="application/json", **headers("beto", secret, "b")).json()
    assert not [m for m in again if m["_type"] == "transition"]


def test_push_is_pending_only_with_server_and_topic(post, watcher, settings, beto):
    settings.NTFY_URL = ""
    beto.ntfy_topic = "beto-casa"
    beto.save()
    ride_to_school(post)
    assert Alert.objects.get().ntfy_status == "none"
    Alert.objects.all().delete()
    Rule.objects.update(state="outside", pending=0, last_point_at=None)
    settings.NTFY_URL = "https://ntfy.home.example"
    ride_to_school(post, back=30)
    assert Alert.objects.get().ntfy_status == "pending"


def test_delivery_posts_to_the_self_hosted_ntfy_and_retries(post, watcher, settings, beto):
    settings.NTFY_URL, settings.NTFY_TOKEN = "https://ntfy.home.example", "tk"
    beto.ntfy_topic = "beto-casa"
    beto.save()
    ride_to_school(post)
    with mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
        assert delivery.send_pending() == 0
    alert = Alert.objects.get()
    assert alert.ntfy_status == "pending" and alert.ntfy_tries == 1
    with mock.patch("urllib.request.urlopen") as urlopen:
        assert delivery.send_pending() == 1
    request = urlopen.call_args[0][0]
    assert request.full_url == "https://ntfy.home.example/beto-casa"
    assert request.headers["Authorization"] == "Bearer tk"
    assert request.data == "Ana llegó a Escuela".encode()


def test_DEV_03_gaps_open_close_and_remind_after_three(post, phone, ana):
    device = phone[0]
    now = timezone.now()
    Device.objects.filter(pk=device.pk).update(status={"bo": 1, "ps": 0})
    for days in (6, 4, 2):
        Device.objects.filter(pk=device.pk).update(last_point_at=now - timedelta(days=days))
        rules.check_gaps(now)
        DeviceGap.objects.filter(ended_at__isnull=True).update(
            ended_at=now - timedelta(days=days) + timedelta(hours=2)
        )
    reminder = Alert.objects.get(kind="gap")
    assert reminder.receiver == ana and "optimización de batería" in reminder.text
    rules.check_gaps(now)
    assert Alert.objects.filter(kind="gap").count() == 1  # once a week at most
    Device.objects.filter(pk=device.pk).update(last_point_at=now - timedelta(hours=1))
    rules.check_gaps(now)
    assert DeviceGap.objects.filter(ended_at__isnull=True).count() == 1
    post(location(9.955, -84.09))
    assert not DeviceGap.objects.filter(ended_at__isnull=True).exists()


def test_DEV_03_status_causes_read_the_real_android_codes():
    # The values a real phone can send: battery optimization on, hibernation on, foreground-only location.
    causes = rules.status_causes({"wifi": 1, "bo": 1, "hib": 1, "loc": -2})
    assert causes == [
        "la optimización de batería está activa para OwnTracks",
        "Android puede pausar OwnTracks por falta de uso",
        "OwnTracks no tiene permiso de ubicación todo el tiempo",
    ]
    assert rules.status_causes({"bo": 0, "ps": 0, "hib": 0, "loc": 0}) == []
