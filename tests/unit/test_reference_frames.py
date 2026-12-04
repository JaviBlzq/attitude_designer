"""Direction, sign, numerical and independent-reference tests for mission frames."""

import numpy as np
import pytest

from stk_attitude_designer.engine.rotations import ypr321_to_body_to_reference
from stk_attitude_designer.geometry.frames import (
    VVLHFrame,
    compute_gmst_rad,
    construct_vvlh_frame,
    teme_to_ecef,
    teme_to_ecef_matrix,
)
from stk_attitude_designer.geometry.wgs84 import WGS84_OMEGA


def test_gmst_j2000_and_erfa_iau82_reference():
    assert compute_gmst_rad(2451545) == pytest.approx(np.deg2rad(280.460618375), abs=1e-14)
    # ERFA/SOFA independent reference, t_gmst82, not computed by the code under test:
    # https://github.com/liberfa/erfa/blob/master/src/t_erfa_c.c
    assert compute_gmst_rad(2400000.5, 53736.0) == pytest.approx(
        1.754174981860675096,
        abs=1e-12,
        rel=0,
    )


def test_gmst_contains_daily_rotation_not_only_precession():
    start = compute_gmst_rad(2451545)
    quarter = (compute_gmst_rad(2451545, 0.25) - start) % (2 * np.pi)
    assert np.rad2deg(quarter) == pytest.approx(90.2464118416, abs=1e-9)
    assert 0 <= compute_gmst_rad(2400000.5) < 2 * np.pi


def test_split_jd_preserves_small_time_increment():
    # A 10 microsecond increment cannot be represented in a single contemporary JD.
    delta = compute_gmst_rad(2451545, 1e-5 / 86400) - compute_gmst_rad(2451545)
    assert delta == pytest.approx(7.2921158553e-10, rel=3e-6, abs=0)


@pytest.mark.parametrize("jd", [2400000.5, 2451545, 2461300.25])
def test_rotation_matrix_inverse_and_geo_velocity_transport(jd):
    rotation = teme_to_ecef_matrix(jd)
    np.testing.assert_allclose(rotation @ rotation.T, np.eye(3), atol=1e-14, rtol=0)
    assert abs(np.linalg.det(rotation) - 1) < 1e-14
    radius = 42164000
    position, velocity = teme_to_ecef([radius, 0, 0], [0, WGS84_OMEGA * radius, 0], jd)
    assert np.linalg.norm(velocity) < 1e-10
    np.testing.assert_allclose(rotation.T @ position, [radius, 0, 0], atol=1e-8, rtol=0)


def test_earth_rotation_sign_and_transport_against_independent_angle():
    # Vallado's reduced TEME -> PEF equations at ERFA's independent GMST82 epoch.
    theta = 1.754174981860675096
    r = np.array([7000000, -1200000, 2100000])
    v = np.array([1000, 7300, -1200])
    c, s = np.cos(theta), np.sin(theta)
    expected_r = np.array([c * r[0] + s * r[1], -s * r[0] + c * r[1], r[2]])
    expected_v = np.array(
        [
            c * v[0] + s * v[1] + WGS84_OMEGA * expected_r[1],
            -s * v[0] + c * v[1] - WGS84_OMEGA * expected_r[0],
            v[2],
        ]
    )
    actual_r, actual_v = teme_to_ecef(r, v, 2400000.5, 53736)
    np.testing.assert_allclose(actual_r, expected_r, atol=1e-6, rtol=0)
    np.testing.assert_allclose(actual_v, expected_v, atol=1e-9, rtol=0)


@pytest.mark.parametrize(
    "r,v,expected",
    [
        ([7000000, 0, 0], [0, 7500, 0], [[0, 1, 0], [0, 0, -1], [-1, 0, 0]]),
        # Doc 05's polar benchmark has a Y-sign typo (P1-04): v cross r is +Y.
        ([0, 0, 7000000], [-7500, 0, 0], [[-1, 0, 0], [0, 1, 0], [0, 0, -1]]),
        ([7000000, 0, 0], [0, -7500, 0], [[0, -1, 0], [0, 0, 1], [-1, 0, 0]]),
    ],
)
def test_equatorial_polar_retrograde_axis_signs(r, v, expected):
    frame = construct_vvlh_frame(r, v)
    np.testing.assert_allclose(frame.r_ecef_to_vvlh, expected, atol=1e-15, rtol=0)


def test_arbitrary_frames_orthonormality_and_along_track_projection():
    rng = np.random.default_rng(824)
    for _ in range(200):
        r, v = rng.normal(size=(2, 3)) * np.array([[7e6], [7500]])
        frame = construct_vvlh_frame(r, v)
        rotation = frame.r_ecef_to_vvlh
        np.testing.assert_allclose(rotation @ rotation.T, np.eye(3), atol=1e-14, rtol=0)
        assert abs(np.linalg.det(rotation) - 1) < 1e-14
        horizontal = v - np.dot(v, r) / np.dot(r, r) * r
        assert np.dot(frame.x_axis, horizontal) > 0
        np.testing.assert_allclose(frame.z_axis, -r / np.linalg.norm(r), atol=1e-14, rtol=0)


def test_ecef_velocity_is_not_interchanged_with_inertial_velocity():
    r, v = teme_to_ecef([7e6, 0, 0], [0, 1000, 7400], 2451545)
    relative_frame = construct_vvlh_frame(r, v)
    inertial_frame = construct_vvlh_frame(r, teme_to_ecef_matrix(2451545) @ [0, 1000, 7400])
    assert np.linalg.norm(relative_frame.x_axis - inertial_frame.x_axis) > 0.05


def test_body_axes_and_sensor_boresight_with_existing_rotation_convention():
    frame = construct_vvlh_frame([7e6, 0, 0], [0, 7500, 0])
    boresight = np.array([0, 0, 1])  # Sensor +Z; identity body mounting.
    np.testing.assert_array_equal(frame.r_vvlh_to_ecef @ boresight, [-1, 0, 0])
    body_to_vvlh = ypr321_to_body_to_reference(
        np.array([6.0]), np.array([4.0]), np.array([-3.0])
    ).as_matrix()[0]
    body_to_ecef = frame.r_vvlh_to_ecef @ body_to_vvlh
    np.testing.assert_allclose(
        body_to_ecef.T @ (body_to_ecef @ boresight), boresight, atol=1e-14, rtol=0
    )
    # Positive body roll rotates +Z towards -Y in the existing active convention.
    roll = ypr321_to_body_to_reference(np.array([6.0]), np.array([0.0]), np.array([0.0]))
    assert roll.apply(boresight)[0, 1] < 0
    pitch = ypr321_to_body_to_reference(np.array([0.0]), np.array([6.0]), np.array([0.0]))
    assert pitch.apply(boresight)[0, 0] > 0


def test_frame_arrays_are_not_mutable_aliases():
    axes = np.eye(3)
    frame = VVLHFrame(*axes)
    axes[0, 0] = 10
    assert frame.x_axis[0] == 1
    with pytest.raises(ValueError):
        frame.x_axis[0] = 10
    with pytest.raises(ValueError):
        VVLHFrame([1, 0, 0], [0, 1, 0], [0, 0, -1])


@pytest.mark.parametrize(
    "r,v",
    [
        ([0, 0, 0], [0, 1, 0]),
        ([1, 0, 0], [0, 0, 0]),
        ([1, 0, 0], [1, 0, 0]),
        ([1, 0, 0], [1, 1e-14, 0]),
        ([np.nan, 0, 0], [0, 1, 0]),
        ([1, 2], [0, 1, 0]),
    ],
)
def test_singular_or_invalid_vvlh_states(r, v):
    with pytest.raises(ValueError):
        construct_vvlh_frame(r, v)


@pytest.mark.parametrize("jd,fraction", [(np.nan, 0), (0, np.inf)])
def test_nonfinite_julian_date(jd, fraction):
    with pytest.raises(ValueError):
        compute_gmst_rad(jd, fraction)


def test_invalid_teme_state():
    with pytest.raises(ValueError):
        teme_to_ecef([0, 0, 0], [0, np.nan, 0], 2451545)
