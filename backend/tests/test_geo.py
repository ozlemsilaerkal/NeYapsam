import pytest

from app.recommendation.geo import bounding_box, haversine_km


def test_same_point_is_zero():
    assert haversine_km(37.2, 28.36, 37.2, 28.36) == 0


def test_one_degree_latitude_is_about_111_km():
    # Küre üzerinde 1 derecelik yay = 2πR / 360 = 111,19 km
    assert haversine_km(0, 0, 1, 0) == pytest.approx(111.19, abs=0.01)


def test_distance_is_symmetric():
    a = haversine_km(37.2153, 28.3636, 37.0344, 27.4305)
    b = haversine_km(37.0344, 27.4305, 37.2153, 28.3636)
    assert a == pytest.approx(b)


def test_bounding_box_contains_points_within_radius():
    min_lat, max_lat, min_lon, max_lon = bounding_box(37.2, 28.4, 10)
    # 10 km'lik kutunun kenarı merkeze ~10 km uzaklıkta olmalı
    assert haversine_km(37.2, 28.4, max_lat, 28.4) == pytest.approx(10, rel=0.01)
    assert haversine_km(37.2, 28.4, 37.2, max_lon) == pytest.approx(10, rel=0.01)
    assert min_lat < 37.2 < max_lat and min_lon < 28.4 < max_lon
