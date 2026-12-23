"""OwnTracks HTTP receive and response (docs/contracts/owntracks-http.md)."""

import time
from unittest import mock

from django.db import DatabaseError
from django.utils import timezone

from tests.conftest import headers, load_day, location, place, share
from tracker.models import Device, IngestReject, PendingCommand, Place, Point, TransitionEvent


def replay(post, doc):
    return [post(m) for m in doc["messages"]]


def test_LOC_01_replayed_day_stores_every_location(post, ana):
    responses = replay(post, load_day())
    assert all(r.status_code == 200 for r in responses)
    assert Point.objects.filter(subject=ana.subject).count() == 13
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point.trigger == "u"


def test_DAT_01_repeated_message_is_stored_once(post):
    msg = location(9.955, -84.09)
    post(msg)
    post(msg)
    assert Point.objects.count() == 1


def test_C_5_SSID_and_BSSID_never_reach_the_database(post):
    post(location(9.955, -84.09, SSID="FakeNet", BSSID="00:11:22:33:44:55", wifi_extra=1))
    p = Point.objects.get()
    assert "SSID" not in (p.extra or {}) and "BSSID" not in (p.extra or {})
    assert p.extra == {"wifi_extra": 1}  # unknown fields are kept, so new app versions lose nothing


def test_F7_malformed_location_gets_200_and_a_reject_row(post):
    r = post({"_type": "location", "lat": 999, "lon": 0, "tst": int(time.time())})
    assert r.status_code == 200 and isinstance(r.json(), list)
    assert Point.objects.count() == 0
    assert IngestReject.objects.get().reason == "bad lat/lon"


def test_future_and_ancient_timestamps_are_rejected(post):
    post(location(9.955, -84.09, tst=time.time() + 3600))
    post(location(9.955, -84.09, tst=1000))
    assert Point.objects.count() == 0 and IngestReject.objects.count() == 2


def test_not_json_and_unknown_type_are_rejected(post):
    post(b"{not json")
    post({"_type": "selfie"})
    post({"_type": "encrypted", "data": "abc"})
    post({"_type": "lwt", "tst": 1})  # ignored, not rejected
    assert IngestReject.objects.count() == 3


def test_empty_body_returns_empty_array(post):
    assert post(b"").json() == []


def test_DAT_02_late_point_is_flagged(post):
    post(location(9.955, -84.09, tst=time.time() - 3600))
    assert Point.objects.get().flags & Point.LATE


def test_DAT_02_implausible_jump_is_flagged_and_not_latest(post, ana):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 120))
    post(location(10.955, -84.09, tst=now - 60))
    jump = Point.objects.get(lat=10.955)
    assert jump.flags & Point.IMPLAUSIBLE
    ana.subject.refresh_from_db()
    assert ana.subject.latest_point.lat == 9.955


def test_low_accuracy_point_is_flagged(post):
    post(location(9.955, -84.09, acc=900))
    assert Point.objects.get().flags & Point.LOW_ACCURACY


def test_status_waypoints_and_transition_are_stored(post, phone):
    replay(post, load_day())
    device = Device.objects.get()
    assert device.status["bo"] == 1
    gym = Place.objects.get(name="Gimnasio")
    assert gym.source == Place.PHONE and not gym.approved  # the owner approves phone places
    assert TransitionEvent.objects.get().event == "enter"


# ---- auth (ACC-02) ----------------------------------------------------------------------------------------


def test_ACC_02_no_auth_and_wrong_secret_get_401(client, phone):
    assert client.post("/pub", b"{}", content_type="application/json").status_code == 401
    r = client.post("/pub", b"{}", content_type="application/json", **headers("ana", "wrong"))
    assert r.status_code == 401


def test_ACC_02_1_header_mismatch_gets_403(client, phone):
    _, secret = phone
    h = headers("ana", secret)
    h["HTTP_X_LIMIT_U"] = "beto"
    assert client.post("/pub", b"{}", content_type="application/json", **h).status_code == 403


def test_ACC_02_2_revoked_device_gets_403(post, phone):
    device = phone[0]
    device.revoked_at = timezone.now()
    device.save()
    assert post(location(9.955, -84.09)).status_code == 403
    assert Point.objects.count() == 0


def test_inactive_user_gets_403(post, ana):
    ana.is_active = False
    ana.save()
    assert post(location(9.955, -84.09)).status_code == 403


def test_OPS_refused_phone_requests_are_logged_without_the_secret(client, phone, caplog):
    _, secret = phone
    cases = [
        (headers("ana", "wrong-secret-xyz"), "wrong-secret"),
        (headers("ana", secret, device="other"), "unknown-user-or-device"),
        ({**headers("ana", secret), "HTTP_X_LIMIT_U": "beto"}, "user-header-mismatch"),
    ]
    for h, reason in cases:
        caplog.clear()
        client.post("/pub", b"{}", content_type="application/json", **h)
        assert f"reason={reason}" in caplog.text
        assert "wrong-secret-xyz" not in caplog.text and secret not in caplog.text


def test_too_large_body_gets_413(post):
    assert post(b"{" + b" " * 70_000 + b"}").status_code == 413


def test_OPS_01_2_database_error_gets_503_so_the_phone_retries(post):
    with mock.patch("tracker.owntracks.handle", side_effect=DatabaseError("locked")):
        assert post(location(9.955, -84.09)).status_code == 503


# ---- response (LOC-01.4, LOC-05.4, COM-02, DEV-03.3) ------------------------------------------------------


def test_LOC_01_4_no_share_means_no_friend_in_the_response(post, beto):
    out = post(location(9.955, -84.09)).json()
    assert not [m for m in out if m["_type"] in ("card", "location")]


def test_LOC_01_4_live_share_sends_card_and_latest_point(post, beto, ana, phone):
    from tracker.models import Device as D

    d = D.objects.create(subject=beto.subject, label="b", ot_device="b", secret_hash="x")
    Point.objects.create(
        subject=beto.subject, device=d, recorded_at=timezone.now(), lat=9.965, lon=-84.07, acc=5
    )
    beto.subject.latest_point = Point.objects.get(device=d)
    beto.subject.save()
    share(beto.subject, ana, live=True)
    out = post(location(9.955, -84.09)).json()
    assert {"_type": "card", "tid": "BE", "name": "Beto"} in out
    friend = next(m for m in out if m["_type"] == "location")
    assert friend["tid"] == "BE" and friend["topic"] == "owntracks/beto/be"
    again = post(location(9.956, -84.09)).json()
    assert not [m for m in again if m["_type"] == "card"]  # cards only when they change or once a day


def test_LOC_05_4_places_are_sent_once_with_clear_first(post, ana):
    place(ana)
    out = post(location(9.955, -84.09)).json()
    actions = [m.get("action") for m in out if m["_type"] == "cmd"]
    assert actions[:2] == ["clearWaypoints", "setWaypoints"]
    wps = next(m for m in out if m.get("action") == "setWaypoints")["waypoints"]["waypoints"]
    assert wps[0]["desc"] == "Escuela" and wps[0]["rad"] == 150
    again = post(location(9.956, -84.09)).json()
    assert "setWaypoints" not in [m.get("action") for m in again]


def test_COM_02_2_request_location_sends_report_location_once(post, ana, phone):
    from tracker.owntracks import request_location

    request_location(ana.subject)
    out = post(location(9.955, -84.09)).json()
    assert {"_type": "cmd", "action": "reportLocation"} in out
    assert PendingCommand.objects.get().sent_at is not None
    assert {"_type": "cmd", "action": "reportLocation"} not in post(location(9.956, -84.09)).json()


def test_DEV_03_3_status_is_asked_once_a_day(post):
    first = post(location(9.955, -84.09)).json()
    second = post(location(9.956, -84.09)).json()
    assert {"_type": "cmd", "action": "status"} in first
    assert {"_type": "cmd", "action": "status"} not in second
