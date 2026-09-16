"""Analytical and numerical WGS84 gates; no GIS or renderer required."""

import numpy as np
import pytest

from stk_attitude_designer.geometry.wgs84 import (
    WGS84_A,
    WGS84_B,
    WGS84_E2,
    WGS84_F,
    WGS84_MU,
    WGS84_OMEGA,
    ecef_to_geodetic,
    geodetic_to_ecef,
    intersect_ray_wgs84,
    surface_normal_ecef,
)


def test_nga_defining_constants():
    assert WGS84_A == 6378137.0
    assert 1 / WGS84_F == pytest.approx(298.257223563, abs=1e-12)
    assert WGS84_B == pytest.approx(6356752.314245179, abs=1e-9)
    assert WGS84_MU == 3.986004418e14
    assert WGS84_OMEGA == 7.2921150e-5


@pytest.mark.parametrize(
    "lat,lon,expected",
    [
        (0, 0, [WGS84_A, 0, 0]),
        (0, 90, [0, WGS84_A, 0]),
        (90, 0, [0, 0, WGS84_B]),
        (-90, 0, [0, 0, -WGS84_B]),
        (0, 180, [-WGS84_A, 0, 0]),
    ],
)
def test_geodetic_known_axes(lat, lon, expected):
    np.testing.assert_allclose(
        geodetic_to_ecef(np.deg2rad(lat), np.deg2rad(lon), 0),
        expected,
        atol=1e-9,
        rtol=0,
    )


def test_10000_point_roundtrip_grid_below_one_micrometre():
    # Deterministic Cartesian grid, including the stricter Doc 15 2000 km ceiling.
    errors = []
    for lat in np.deg2rad(np.linspace(-89, 89, 25)):
        for lon in np.deg2rad(np.linspace(-180, 180, 25)):
            for altitude in np.linspace(0, 2e6, 16):
                point = geodetic_to_ecef(lat, lon, altitude)
                recovered = ecef_to_geodetic(point)
                assert abs(recovered[0] - lat) < 1e-13
                assert abs(recovered[2] - altitude) < 1e-6
                errors.append(np.linalg.norm(geodetic_to_ecef(*recovered) - point))
    assert max(errors) < 1e-6, f"Worst roundtrip: {max(errors):.3e} m"


@pytest.mark.parametrize(
    "lat,lon,height",
    [
        (90, 0, 561000),
        (-90, 0, 561000),
        (89.999999999, 128, 1000),
        (45, -123, 561000),
        (-45, 179.999, -400),
        (0, 0, 35786000),
    ],
)
def test_poles_subsurface_and_geo_roundtrips(lat, lon, height):
    point = geodetic_to_ecef(np.deg2rad(lat), np.deg2rad(lon), height)
    np.testing.assert_allclose(geodetic_to_ecef(*ecef_to_geodetic(point)), point, rtol=0, atol=1e-7)


@pytest.mark.parametrize("sign", [-1, 1])
def test_exact_pole_longitude_convention(sign):
    assert ecef_to_geodetic([0, 0, sign * (WGS84_B + 100)]) == (
        sign * np.pi / 2,
        0,
        100,
    )


@pytest.mark.parametrize(
    "sat,ray,point,lat,lon",
    [
        ([WGS84_A + 560000, 0, 0], [-1, 0, 0], [WGS84_A, 0, 0], 0, 0),
        ([0, 0, WGS84_B + 560000], [0, 0, -1], [0, 0, WGS84_B], 90, 0),
        ([0, 0, -WGS84_B - 560000], [0, 0, 1], [0, 0, -WGS84_B], -90, 0),
    ],
)
def test_nadir_intersection(sat, ray, point, lat, lon):
    hit = intersect_ray_wgs84(sat, ray)
    assert hit is not None
    np.testing.assert_allclose(hit.intercept_ecef, point, atol=1e-8, rtol=0)
    assert hit.slant_range_km == pytest.approx(560, abs=1e-10)
    assert hit.lat_deg == pytest.approx(lat, abs=1e-12)
    assert hit.lon_deg == pytest.approx(lon, abs=1e-12)
    assert hit.off_nadir_deg == pytest.approx(0, abs=1e-12)
    assert hit.incidence_deg == pytest.approx(0, abs=1e-12)
    assert hit.elevation_deg == pytest.approx(90, abs=1e-12)


def test_first_hit_and_nonunit_direction_and_readonly_result():
    sat = np.array([WGS84_A + 1, 0, 0])
    hit = intersect_ray_wgs84(sat, [-30, 0, 0])
    assert hit.slant_range_km == pytest.approx(0.001, abs=1e-12)
    assert hit.intercept_ecef[0] > 0  # Not the far-side quadratic root.
    sat[0] = 0
    with pytest.raises(ValueError):
        hit.intercept_ecef[0] = 0
    with pytest.raises(ValueError):
        hit.intercept_ecef.setflags(write=True)


def test_limb_tangent_and_nearby_hit_miss():
    radius = WGS84_A + 560000
    horizon = np.arcsin(WGS84_A / radius)

    def ray(angle):
        return [-np.cos(angle), np.sin(angle), 0]

    tangent = intersect_ray_wgs84([radius, 0, 0], ray(horizon))
    assert tangent is not None
    assert tangent.slant_range_km == pytest.approx(
        np.sqrt(radius**2 - WGS84_A**2) / 1000,
        abs=1e-4,
    )
    assert tangent.incidence_deg == pytest.approx(90, abs=2e-6)
    assert intersect_ray_wgs84([radius, 0, 0], ray(horizon - 1e-8)) is not None
    assert intersect_ray_wgs84([radius, 0, 0], ray(horizon + 1e-8)) is None
    assert intersect_ray_wgs84([radius, 0, 0], [1, 0, 0]) is None
    assert intersect_ray_wgs84([radius, 0, 0], [0, 1, 0]) is None


def test_oblique_intersection_surface_angles_and_nadir_distinction():
    lat, lon = np.deg2rad([45, 30])
    sat = geodetic_to_ecef(lat, lon, 561000)
    normal = np.array([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)])
    normal_hit = intersect_ray_wgs84(sat, -normal)
    np.testing.assert_allclose(
        normal_hit.intercept_ecef, geodetic_to_ecef(lat, lon, 0), atol=1e-8, rtol=0
    )
    assert normal_hit.incidence_deg < 1e-10
    assert normal_hit.off_nadir_deg > 0.1
    radial_hit = intersect_ray_wgs84(sat, -sat)
    assert radial_hit.off_nadir_deg < 1e-10
    assert radial_hit.incidence_deg > 0.1
    assert np.linalg.norm(radial_hit.intercept_ecef - normal_hit.intercept_ecef) > 1000
    p = radial_hit.intercept_ecef
    assert (p[0] ** 2 + p[1] ** 2) / WGS84_A**2 + p[2] ** 2 / WGS84_B**2 == pytest.approx(
        1,
        abs=1e-14,
    )
    np.testing.assert_allclose(
        surface_normal_ecef(normal_hit.intercept_ecef), normal, atol=1e-14, rtol=0
    )


def test_symmetric_four_ray_projection():
    # Geometry-only precursor to Phase 3: body X along +Y_ECEF, Y along -Z_ECEF.
    sat = [WGS84_A + 561000, 0, 0]
    hits = [
        intersect_ray_wgs84(sat, [-1, sx * np.tan(np.deg2rad(0.25)), sy * np.tan(np.deg2rad(0.75))])
        for sx, sy in [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    ]
    assert all(hit is not None for hit in hits)
    np.testing.assert_allclose(
        [abs(hit.lat_deg) for hit in hits], abs(hits[0].lat_deg), rtol=0, atol=1e-13
    )
    np.testing.assert_allclose(
        [abs(hit.lon_deg) for hit in hits], abs(hits[0].lon_deg), rtol=0, atol=1e-13
    )


@pytest.mark.parametrize("point", [[0, 0, 0], [1, 2], [np.nan, 0, 0], [np.inf, 0, 0]])
def test_invalid_geodetic_inverse(point):
    with pytest.raises(ValueError):
        ecef_to_geodetic(point)


@pytest.mark.parametrize("lat,lon,height", [(2, 0, 0), (0, np.nan, 0), (0, 0, np.inf)])
def test_invalid_geodetic_forward(lat, lon, height):
    with pytest.raises(ValueError):
        geodetic_to_ecef(lat, lon, height)


@pytest.mark.parametrize(
    "sat,ray,nadir",
    [
        ([WGS84_A, 0, 0], [-1, 0, 0], None),
        ([WGS84_A - 1, 0, 0], [-1, 0, 0], None),
        ([WGS84_A + 1, 0, 0], [0, 0, 0], None),
        ([WGS84_A + 1, 0, 0], [np.nan, 0, 0], None),
        ([WGS84_A + 1, 0, 0], [-1, 0, 0], [0, 0, 0]),
        ([np.inf, 0, 0], [-1, 0, 0], None),
    ],
)
def test_invalid_ray_geometry_is_not_silently_a_space_miss(sat, ray, nadir):
    with pytest.raises(ValueError):
        intersect_ray_wgs84(sat, ray, nadir)


def test_bowring_refinement_is_necessary_at_leo_altitude():
    lat = np.pi / 4
    point = geodetic_to_ecef(lat, 0, 561000)
    p, _, z = point
    theta = np.arctan2(z * WGS84_A, p * WGS84_B)
    initial = np.arctan2(
        z + WGS84_E2 / (1 - WGS84_E2) * WGS84_B * np.sin(theta) ** 3,
        p - WGS84_E2 * WGS84_A * np.cos(theta) ** 3,
    )
    assert abs(initial - lat) > 3e-10
    assert abs(ecef_to_geodetic(point)[0] - lat) < 1e-15
