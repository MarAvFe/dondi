"""Suggested places (LOC-12) and history range presets (LOC-03.5)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from tests.conftest import place, share
from tracker import suggest
from tracker.models import Point, Ride

CAFE = (9.9650, -84.0600)  # fake area (C-11)


def visit(device, days_ago, minutes=120, at=CAFE, spread_m=0):
    """A ride in, a stop with a point each 15 min, a ride out."""
    t = timezone.now().replace(hour=8, minute=0, second=0, microsecond=0) - timedelta(days=days_ago)
    sub = device.subject
    Ride.objects.create(
        subject=sub, started_at=t, ended_at=t + timedelta(minutes=10), distance_m=3000, auto_type="drive"
    )
    stop = t + timedelta(minutes=10)
    for k in range(0, minutes + 1, 15):
        dlat = (spread_m / 111_000) * (k % 2)  # every second point jumps spread_m north
        Point.objects.create(
            subject=sub, device=device, recorded_at=stop + timedelta(minutes=k), lat=at[0] + dlat, lon=at[1]
        )
    out = stop + timedelta(minutes=minutes)
    Ride.objects.create(
        subject=sub, started_at=out, ended_at=out + timedelta(minutes=10), distance_m=3000, auto_type="drive"
    )


@pytest.fixture
def device(phone):
    return phone[0]


def test_LOC_12_1_three_long_visits_make_a_suggestion(device, ana):
    for d in (3, 5, 9):
        visit(device, d)
    [g] = suggest.suggestions(ana, ana.subject)
    assert g["visits"] == 3 and g["hours"] == 6
    assert abs(g["lat"] - CAFE[0]) < 0.0005 and abs(g["lon"] - CAFE[1]) < 0.0005


def test_LOC_12_1_two_visits_or_short_visits_are_not_enough(device, ana):
    visit(device, 3)
    visit(device, 5)
    for d in (6, 7):
        visit(device, d, minutes=50)
    assert suggest.suggestions(ana, ana.subject) == []


def test_LOC_12_1_only_the_last_30_days_count(device, ana):
    for d in (3, 40, 45):
        visit(device, d)
    assert suggest.suggestions(ana, ana.subject) == []


def test_LOC_12_2_a_saved_place_is_not_suggested_again(device, ana):
    for d in (3, 5, 9):
        visit(device, d)
    place(ana, name="Café", lat=CAFE[0], lon=CAFE[1], radius_m=100)
    assert suggest.suggestions(ana, ana.subject) == []


def test_LOC_12_1_a_visit_is_placed_where_the_ride_ended_not_at_stray_points(device, ana):
    for d in (3, 5, 9):
        visit(device, d, spread_m=600)  # every second point of the stop is 600 m off, as real phones do
    [g] = suggest.suggestions(ana, ana.subject)
    assert abs(g["lat"] - CAFE[0]) < 0.0005


def test_LOC_12_3_suggestions_come_only_from_the_users_own_data(client, device, ana, beto):
    for d in (3, 5, 9):
        visit(device, d)
    share(ana.subject, beto, live=True, history=True)
    client.force_login(beto)
    assert "Lugares sugeridos" not in client.get("/lugares/").content.decode()
    client.force_login(ana)
    body = client.get("/lugares/").content.decode()
    assert "Lugares sugeridos" in body and "3 visitas" in body
    assert "&quot;lat&quot;: 9.965" in body  # JSON from Python, not "9,965" from the Spanish locale


def test_LOC_03_6_history_opens_on_the_own_subject(client, ana, beto):
    share(ana.subject, beto, history=True)  # "ana" sorts first; beto must still open on beto
    client.force_login(beto)
    body = client.get("/historial/").content.decode()
    assert f'<option value="{beto.subject.id}" selected>' in body
    assert f'<option value="{ana.subject.id}">' in body


def test_LOC_03_5_history_opens_on_the_last_month(client, ana):
    client.force_login(ana)
    body = client.get("/historial/").content.decode()
    month_ago = (timezone.localdate() - timedelta(days=30)).isoformat()
    assert f'value="{month_ago}"' in body
    for label in ("1 mes", "1 semana", "1 día", "Personalizado"):
        assert label in body
    today = timezone.localdate().isoformat()
    r = client.get(f"/web/route.json?subject={ana.subject.id}&from={month_ago}&to={today}")
    assert r.status_code == 200  # 31 days fit HISTORY_MAX_DAYS
