"""Automatic move mode during a ride (DRV-07)."""

import time

from tests.conftest import location
from tracker import modes
from tracker.models import PendingCommand

SET_MOVE = {
    "_type": "cmd",
    "action": "setConfiguration",
    "configuration": {"_type": "configuration", "monitoring": 2},
}
SET_SIGNIFICANT = {**SET_MOVE, "configuration": {"_type": "configuration", "monitoring": 1}}


def cmds(response):
    return [m for m in response.json() if m.get("action") == "setConfiguration"]


def test_DRV_07_1_fast_phone_in_significant_mode_gets_move_mode(post):
    now = time.time()
    assert cmds(post(location(9.955, -84.09, tst=now - 120, m=1, vel=0))) == []
    assert cmds(post(location(9.960, -84.08, tst=now - 60, m=1, vel=40))) == [SET_MOVE]


def test_DRV_07_1_speed_between_points_counts_when_vel_is_missing(post):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 120, m=1))
    assert cmds(post(location(9.960, -84.09, tst=now - 60, m=1))) == [SET_MOVE]  # 556 m in 60 s = 33 km/h


def test_DRV_07_1_walking_and_gps_noise_do_not_switch(post):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 300, m=1))
    assert cmds(post(location(9.9553, -84.09, tst=now - 240, m=1, vel=5))) == []  # walking
    assert cmds(post(location(9.9563, -84.09, tst=now - 230, m=1))) == []  # 10 s apart: too short to judge


def test_DRV_07_2_still_phone_in_move_mode_goes_back_to_significant(post):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 420, m=2, vel=30))
    for i, back in enumerate(range(360, 0, -60)):
        out = post(location(9.9691 + i * 0.00001, -84.05, tst=now - back, m=2, vel=0))
    assert cmds(out) == [SET_SIGNIFICANT]


def test_DRV_07_2_short_stop_keeps_move_mode(post):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 200, m=2, vel=30))
    out = None
    for back in (120, 60):
        out = post(location(9.9691, -84.05, tst=now - back, m=2, vel=0))
    assert cmds(out) == []  # 2 min still at a red light is not the end of the ride


def test_DRV_07_3_quiet_and_manual_modes_are_left_alone(post):
    now = time.time()
    for mode in (-1, 0):
        assert cmds(post(location(9.955, -84.09 + mode * 0.01, tst=now - 100 + mode, m=mode, vel=80))) == []


def test_DRV_07_no_repeat_while_the_phone_has_not_switched(post):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 90, m=1, vel=40))
    assert cmds(post(location(9.960, -84.09, tst=now - 60, m=1, vel=40))) == []  # asked 1 POST ago
    assert PendingCommand.objects.filter(action="setConfiguration").count() == 1


def test_DRV_07_4_setting_off_sends_nothing_and_qr_keeps_remote_config_off(post, settings, client, ana):
    import base64
    import json

    settings.AUTO_MOVE_MODE = False
    assert cmds(post(location(9.955, -84.09, m=1, vel=60))) == []
    client.force_login(ana)
    html = client.post("/telefonos/", {"label": "otro"}).content.decode()
    config = json.loads(base64.b64decode(html.split('href="owntracks:///config?inline=')[1].split('"')[0]))
    assert config["remoteConfiguration"] is False
    settings.AUTO_MOVE_MODE = True
    html = client.post("/telefonos/", {"label": "otro2"}).content.decode()
    config = json.loads(base64.b64decode(html.split('href="owntracks:///config?inline=')[1].split('"')[0]))
    assert config["remoteConfiguration"] is True


def test_DRV_07_3_only_the_monitoring_key_is_ever_sent(post):
    post(location(9.955, -84.09, m=1, vel=60))
    (cmd,) = PendingCommand.objects.filter(action="setConfiguration")
    assert cmd.payload == {"configuration": {"_type": "configuration", "monitoring": 2}}
    assert set(cmd.payload["configuration"]) == {"_type", "monitoring"}
    assert modes.STOP_S == 300 and modes.MOVING_KMH == 20


# ---- owner controls (DRV-07.5, DRV-07.6) ----------------------------------------------------------------------


def configs(response):
    return [m["configuration"] for m in cmds(response)]


def test_DRV_07_5_switched_off_phone_gets_no_move_mode(client, post, phone, ana):
    client.force_login(ana)
    client.post(f"/telefonos/{phone[0].id}/movimiento/", {"move_interval_s": ""})
    now = time.time()
    post(location(9.955, -84.09, tst=now - 120, m=1, vel=0))
    assert cmds(post(location(9.960, -84.08, tst=now - 60, m=1, vel=40))) == []


def test_DRV_07_5_switching_off_in_move_mode_sends_significant_mode_at_once(client, post, phone, ana):
    now = time.time()
    post(location(9.955, -84.09, tst=now - 60, m=2, vel=40))
    client.force_login(ana)
    client.post(f"/telefonos/{phone[0].id}/movimiento/", {"move_interval_s": ""})
    assert cmds(post(location(9.960, -84.08, tst=now - 30, m=2, vel=40))) == [SET_SIGNIFICANT]


def test_DRV_07_6_interval_sets_the_two_phone_keys_and_survives_a_mode_request(client, post, phone, ana):
    client.force_login(ana)
    client.post(f"/telefonos/{phone[0].id}/movimiento/", {"auto_move": "on", "move_interval_s": "10"})
    now = time.time()
    first = post(location(9.955, -84.09, tst=now - 120, m=1, vel=0))
    assert configs(first) == [
        {"_type": "configuration", "moveModeLocatorInterval": 10, "pegLocatorFastestIntervalToInterval": True}
    ]
    client.post(f"/telefonos/{phone[0].id}/movimiento/", {"auto_move": "on", "move_interval_s": ""})
    got = configs(post(location(9.960, -84.08, tst=now - 60, m=1, vel=40)))
    assert {"_type": "configuration", "monitoring": 2} in got  # the mode request does not drop the interval
    assert {
        "_type": "configuration",
        "moveModeLocatorInterval": 10,
        "pegLocatorFastestIntervalToInterval": False,
    } in got


def test_DRV_07_6_only_listed_intervals(client, phone, ana):
    client.force_login(ana)
    assert client.post(f"/telefonos/{phone[0].id}/movimiento/", {"move_interval_s": "1"}).status_code == 404
    phone[0].refresh_from_db()
    assert phone[0].auto_move and phone[0].move_interval_s is None


def test_DRV_07_5_the_phones_page_shows_the_controls(client, phone, ana):
    client.force_login(ana)
    body = client.get("/telefonos/").content.decode()
    assert "Modo movimiento automático" in body and "un punto cada" in body
