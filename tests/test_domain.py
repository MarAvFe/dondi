"""Pure geometry and rule state (LOC-05.2, DAT-02)."""

import pytest

from tracker import domain

SCHOOL = (9.9700, -84.0500)


def test_distance_one_degree_lat_is_about_111_km():
    assert domain.distance_m(0, 0, 1, 0) == pytest.approx(111_195, rel=0.01)


def test_signed_distance_circle_inside_negative_outside_positive():
    assert domain.signed_distance_m(*SCHOOL, center=SCHOOL, radius_m=100) == pytest.approx(-100)
    far = domain.signed_distance_m(SCHOOL[0] + 0.01, SCHOOL[1], center=SCHOOL, radius_m=100)
    assert far == pytest.approx(1012, rel=0.02)


def test_signed_distance_polygon():
    square = [[9.965, -84.06], [9.975, -84.06], [9.975, -84.04], [9.965, -84.04]]
    assert domain.signed_distance_m(9.970, -84.05, polygon=square) < 0
    assert domain.signed_distance_m(9.985, -84.05, polygon=square) > 0


def test_LOC_05_2_classify_uncertain_when_accuracy_covers_the_edge():
    assert domain.classify(-200, 20) == "in"
    assert domain.classify(200, 20) == "out"
    assert domain.classify(10, 100) is None


def test_LOC_05_2_enter_needs_two_points_or_one_sure_point():
    state, pending, event = domain.step("outside", 0, "in", 120)
    assert (state, event) == ("outside", None)
    state, pending, event = domain.step(state, pending, "in", 120)
    assert (state, event) == ("inside", "enter")
    assert domain.step("outside", 0, "in", 20)[2] == "enter"


def test_LOC_05_2_leave_needs_two_points():
    state, pending, event = domain.step("inside", 0, "out", 10)
    assert event is None
    assert domain.step(state, pending, "out", 10)[2] == "leave"


def test_LOC_05_2_uncertain_point_resets_nothing_and_fires_nothing():
    assert domain.step("inside", 1, None, 500) == ("inside", 1, None)


def test_first_point_sets_state_without_event():
    state, _, event = domain.step("unknown", 0, "in", 10)
    assert state == "inside" and event is None


def test_DAT_02_implausible_jump():
    assert domain.implausible((9.955, -84.09, 0), (10.955, -84.09, 60))  # 111 km in a minute
    assert not domain.implausible((9.955, -84.09, 0), (9.965, -84.09, 60))  # under 1 km: ignored
    assert not domain.implausible(None, (9.955, -84.09, 0))


# ---- privacy zones (PRV-01) -----------------------------------------------------------------------------

ZONE = {"center": (9.9700, -84.0500), "radius_m": 150}
SQUARE = {"polygon": [[9.9690, -84.0510], [9.9690, -84.0490], [9.9710, -84.0490], [9.9710, -84.0510]]}


def test_PRV_01_3_border_point_of_a_circle_is_on_the_border_toward_the_reference():
    lat, lon = domain.border_point(9.9850, -84.0500, **ZONE)  # the reference is due north
    assert abs(domain.distance_m(lat, lon, *ZONE["center"]) - 150) < 1
    assert lat > ZONE["center"][0] and abs(lon - ZONE["center"][1]) < 1e-6


def test_PRV_01_3_border_point_of_a_polygon_is_its_nearest_edge_point():
    lat, lon = domain.border_point(9.9750, -84.0500, **SQUARE)  # north of the square
    assert abs(lat - 9.9710) < 1e-6 and abs(lon - (-84.0500)) < 1e-6
    assert abs(domain.signed_distance_m(lat, lon, **SQUARE)) < 0.5


def test_PRV_01_3_border_point_at_the_exact_center_does_not_fail():
    lat, lon = domain.border_point(*ZONE["center"], **ZONE)
    assert abs(domain.distance_m(lat, lon, *ZONE["center"]) - 150) < 1


def test_PRV_01_5_margin_is_the_accuracy_up_to_100_m():
    assert domain.privacy_margin_m(None) == 0
    assert domain.privacy_margin_m(30) == 30
    assert domain.privacy_margin_m(900) == domain.PRIVACY_MARGIN_MAX_M


def test_PRV_01_5_a_vague_point_just_outside_counts_as_inside():
    lat, lon = domain.border_point(9.9850, -84.0500, **ZONE)
    out_lat = lat + 80 / 111320  # 80 m outside, north
    assert domain.zone_containing(out_lat, lon, 100, [ZONE]) is ZONE
    assert domain.zone_containing(out_lat, lon, 10, [ZONE]) is None


def test_PRV_01_3_edge_of_overlapping_zones_is_outside_all_of_them():
    other = {"center": (9.9710, -84.0500), "radius_m": 150}  # covers the north border of ZONE
    edge = domain.privacy_edge(9.9850, -84.0500, [ZONE, other], start=ZONE)
    assert all(domain.signed_distance_m(*edge, **a) >= -1 for a in (ZONE, other))
