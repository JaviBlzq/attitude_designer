"""Phase 3 sensor rays, mounting, WGS84 footprints and ground-motion tests."""

from datetime import datetime, timezone

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from stk_attitude_designer.domain.maneuvers import Axis, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition, SensorGeometryType
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.geometry.frames import construct_vvlh_frame
from stk_attitude_designer.geometry.sensor_footprint import (
    FootprintStatus,
    body_to_vvlh_from_attitude_solution,
    project_footprint,
    project_sensor_series,
)
from stk_attitude_designer.geometry.wgs84 import WGS84_A, geodetic_to_ecef
from stk_attitude_designer.orbit import KeplerianPropagator


EPOCH = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def orbit(times, inclination=0.0):
    return KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, inclination, 120, 0, 0)
    ).propagate(np.asarray(times, dtype=float), EPOCH)


def footprint_at(body_to_vvlh=None, sensor=None):
    state = orbit([0])
    return project_footprint(
        0,
        state.r_ecef_m[0],
        state.r_ecef_to_vvlh[0].T,
        np.eye(3) if body_to_vvlh is None else body_to_vvlh,
        SensorDefinition() if sensor is None else sensor,
    )


def test_rectangular_rays_are_unit_ordered_and_respect_phase1_axes():
    sensor = SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=4)
    boresight, rays = sensor.generate_sensor_rays()
    np.testing.assert_array_equal(boresight, [0, 0, 1])
    np.testing.assert_allclose(np.linalg.norm(rays, axis=1), 1, atol=1e-15, rtol=0)
    assert rays.shape == (4, 3)
    # X is along-track, Y cross-track under identity mount (P3-01).
    assert np.allclose(np.sign(rays[:, 0]), [1, -1, -1, 1])
    assert np.allclose(np.sign(rays[:, 1]), [1, 1, -1, -1])
    assert abs(rays[0, 1]) > abs(rays[0, 0])


def test_conical_rays_are_symmetric_and_unit():
    sensor = SensorDefinition(
        sensor_type=SensorGeometryType.CONICAL, cone_half_angle_deg=10, conical_resolution=32
    )
    boresight, rays = sensor.generate_sensor_rays()
    assert rays.shape == (32, 3)
    np.testing.assert_allclose(np.linalg.norm(rays, axis=1), 1, atol=1e-15, rtol=0)
    np.testing.assert_allclose(rays @ boresight, np.cos(np.deg2rad(10)), atol=1e-15, rtol=0)
    np.testing.assert_allclose(np.sum(rays[:, :2], axis=0), 0, atol=1e-15, rtol=0)


def test_mount_rotation_is_sensor_to_body_with_existing_signs():
    sensor = SensorDefinition(mount_roll_deg=6, mount_pitch_deg=4, mount_yaw_deg=-3)
    expected = Rotation.from_euler("zyx", [-3, 4, 6], degrees=True).as_matrix()
    np.testing.assert_allclose(sensor.r_sensor_to_body, expected, atol=1e-15, rtol=0)
    assert np.linalg.det(sensor.r_sensor_to_body) == pytest.approx(1, abs=1e-15)


def test_nadir_rectangular_footprint_acceptance_metrics():
    result = footprint_at()
    assert result.status == FootprintStatus.VALID
    assert result.center is not None
    assert result.valid_boundary_count == 4
    assert result.swath_width_km == pytest.approx(14.69, abs=0.10)
    assert result.along_track_length_km == pytest.approx(4.90, abs=0.05)
    assert result.area_km2 == pytest.approx(14.69 * 4.90, rel=0.01)
    assert result.center.off_nadir_deg < 1e-12
    assert result.center.incidence_deg < 1e-12


def test_conical_nadir_footprint_is_valid():
    result = footprint_at(
        sensor=SensorDefinition(
            sensor_type=SensorGeometryType.CONICAL,
            cone_half_angle_deg=5,
            conical_resolution=32,
        )
    )
    assert result.status == FootprintStatus.VALID
    assert len(result.boundary_ecef_m) == 32
    assert result.swath_width_km == pytest.approx(result.along_track_length_km)
    assert result.area_km2 > 0


def test_roll_moves_center_cross_track_and_pitch_moves_it_along_track():
    nominal = footprint_at()
    rolled = footprint_at(Rotation.from_euler("x", 6, degrees=True).as_matrix())
    pitched = footprint_at(Rotation.from_euler("y", 6, degrees=True).as_matrix())
    roll_delta = rolled.center.intercept_ecef - nominal.center.intercept_ecef
    pitch_delta = pitched.center.intercept_ecef - nominal.center.intercept_ecef
    state = orbit([0])
    along = state.r_ecef_to_vvlh[0].T[:, 0]
    cross = state.r_ecef_to_vvlh[0].T[:, 1]
    assert abs(np.dot(roll_delta, cross)) > 58000
    assert abs(np.dot(roll_delta, along)) < 100
    assert abs(np.dot(pitch_delta, along)) > 58000
    assert abs(np.dot(pitch_delta, cross)) < 100
    assert np.linalg.norm(roll_delta) == pytest.approx(58993, abs=500)


def test_combined_roll_pitch_is_direct_matrix_composition():
    rotation = Rotation.from_euler("x", 6, degrees=True) * Rotation.from_euler(
        "y", -8, degrees=True
    )
    result = footprint_at(rotation.as_matrix())
    state = orbit([0])
    expected_ray = state.r_ecef_to_vvlh[0].T @ rotation.as_matrix() @ [0, 0, 1]
    np.testing.assert_allclose(result.boresight_ray_ecef, expected_ray, atol=1e-15, rtol=0)
    assert result.status == FootprintStatus.VALID


def test_mounting_attitude_and_offset_are_independent_and_physical():
    nominal = footprint_at()
    mounted = footprint_at(sensor=SensorDefinition(mount_roll_deg=6))
    offset = footprint_at(sensor=SensorDefinition(mount_offset_m=(0, 1, 0)))
    body_roll = footprint_at(Rotation.from_euler("x", 6, degrees=True).as_matrix())
    np.testing.assert_allclose(
        mounted.center.intercept_ecef, body_roll.center.intercept_ecef, atol=1e-8, rtol=0
    )
    assert np.linalg.norm(
        offset.sensor_origin_ecef_m - nominal.sensor_origin_ecef_m
    ) == pytest.approx(1)
    assert np.linalg.norm(
        offset.center.intercept_ecef - nominal.center.intercept_ecef
    ) == pytest.approx(1, abs=1e-9)


def test_partial_corner_miss_does_not_create_polygon():
    result = footprint_at(
        Rotation.from_euler("y", 65, degrees=True).as_matrix(),
        SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=10),
    )
    assert result.status == FootprintStatus.PARTIAL
    assert result.center is not None
    assert result.valid_boundary_count == 2
    assert result.boundary_ecef_m.shape == (0, 3)
    assert result.boundary_lat_lon_deg.shape == (0, 2)


@pytest.mark.parametrize("pitch,count", [(67, 2), (85, 0)])
def test_center_miss_is_no_intersection_even_if_some_corners_hit(pitch, count):
    result = footprint_at(
        Rotation.from_euler("y", pitch, degrees=True).as_matrix(),
        SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=10),
    )
    assert result.status == FootprintStatus.NO_INTERSECTION
    assert result.center is None
    assert result.valid_boundary_count == count
    assert len(result.boundary_ecef_m) == 0


def test_exact_horizon_boresight_tangent_is_structured_not_fabricated():
    horizon = np.rad2deg(np.arcsin(WGS84_A / (WGS84_A + 561000)))
    result = footprint_at(
        Rotation.from_euler("y", horizon, degrees=True).as_matrix(),
        SensorDefinition(fov_cross_track_deg=0.01, fov_along_track_deg=0.01),
    )
    assert result.center is not None
    assert result.center.incidence_deg == pytest.approx(90, abs=2e-5)
    assert result.status == FootprintStatus.PARTIAL


def test_disabled_sensor_is_explicit():
    result = footprint_at(sensor=SensorDefinition(enabled=False))
    assert result.status == FootprintStatus.DISABLED
    assert result.center is None
    assert result.valid_boundary_count == 0


def test_polygon_winding_is_ordered_and_not_self_crossing():
    result = footprint_at()
    state = orbit([0])
    center = result.center.intercept_ecef
    relative = result.boundary_ecef_m - center
    along = state.r_ecef_to_vvlh[0].T[:, 0]
    cross = state.r_ecef_to_vvlh[0].T[:, 1]
    xy = np.column_stack((relative @ along, relative @ cross))
    signed_twice_area = np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - xy[:, 1] * np.roll(xy[:, 0], -1))
    assert abs(signed_twice_area) > 1e6
    assert np.sign(signed_twice_area) != 0


def test_antimeridian_primary_ecef_and_continuous_boundary_representation():
    longitude = np.deg2rad(179.99)
    sat = geodetic_to_ecef(0, longitude, 561000)
    east = np.array([-np.sin(longitude), np.cos(longitude), 0]) * 7000
    frame = construct_vvlh_frame(sat, east)
    result = project_footprint(
        0,
        sat,
        frame.r_vvlh_to_ecef,
        np.eye(3),
        SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=10),
    )
    assert result.status == FootprintStatus.VALID
    assert np.ptp(result.boundary_lat_lon_deg[:, 1]) > 350
    assert np.ptp(result.boundary_lon_unwrapped_deg) < 2
    assert np.all(np.isfinite(result.boundary_ecef_m))


def test_nominal_ground_motion_is_ecef_footprint_velocity_not_satellite_velocity():
    state = orbit(np.arange(0, 60.1, 0.1), inclination=97.6)
    attitudes = np.broadcast_to(np.eye(3), (len(state.time_s), 3, 3))
    solution = project_sensor_series(state, SensorDefinition(), attitudes)
    assert np.all(solution.valid_center)
    assert np.nanmedian(solution.ground_speed_m_s) == pytest.approx(7020, abs=50)
    assert np.nanmedian(solution.ground_velocity_along_m_s) == pytest.approx(7020, abs=50)
    assert np.nanmax(np.abs(solution.ground_velocity_cross_m_s)) < 0.01
    assert np.nanmedian(np.linalg.norm(state.v_ecef_m_s, axis=1)) > 7300
    assert np.nanmedian(solution.ground_speed_m_s) < np.median(
        np.linalg.norm(state.v_ecef_m_s, axis=1)
    )


def test_roll_scan_from_existing_attitude_solution_moves_cross_track():
    project = Project(
        ProjectConfig(duration_s=10, calculation_dt_s=0.1),
        maneuvers=[
            ScanManeuver(
                "roll",
                axis=Axis.ROLL,
                min_angle_deg=-6,
                max_angle_deg=6,
                duration_s=10,
                cycles=1,
                profile=ProfileKind.SINUSOIDAL,
                period_s=10,
            )
        ],
    )
    attitude = generate_solution(project)
    state = orbit(attitude.time_s, inclination=97.6)
    matrices = body_to_vvlh_from_attitude_solution(attitude, state)
    solution = project_sensor_series(state, SensorDefinition(), matrices)
    nominal = project_sensor_series(
        state, SensorDefinition(), np.broadcast_to(np.eye(3), matrices.shape)
    )
    displacement = solution.footprint_center_ecef_m - nominal.footprint_center_ecef_m
    cross_axes = np.swapaxes(state.r_ecef_to_vvlh, 1, 2)[:, :, 1]
    assert np.max(np.abs(np.sum(displacement * cross_axes, axis=1))) > 58000
    np.testing.assert_allclose(
        matrices,
        Rotation.from_euler(
            "zyx",
            np.column_stack((attitude.yaw_deg, attitude.pitch_deg, attitude.roll_deg)),
            degrees=True,
        ).as_matrix(),
        atol=1e-14,
        rtol=0,
    )


def test_series_emits_structured_events_for_partial_and_off_earth():
    state = orbit([0, 1])
    matrices = Rotation.from_euler("y", [[65], [85]], degrees=True).as_matrix()
    result = project_sensor_series(
        state, SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=10), matrices
    )
    assert [event.code for event in result.events] == ["PARTIAL_FOOTPRINT", "BORESIGHT_OFF_EARTH"]
    assert np.isnan(result.ground_speed_m_s).all()


def test_sensor_and_project_roundtrip_without_forcing_legacy_sensor():
    sensor = SensorDefinition(
        name="Cone",
        sensor_type=SensorGeometryType.CONICAL,
        cone_half_angle_deg=8,
        mount_roll_deg=1,
        mount_offset_m=(1, 2, 3),
    )
    assert SensorDefinition.from_dict(sensor.to_dict()) == sensor
    assert Project.from_dict(Project(sensor=sensor).to_dict()).sensor == sensor
    legacy = Project().to_dict()
    assert "sensor" not in legacy
    assert Project.from_dict(legacy).sensor is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"name": ""},
        {"boresight_axis": "-Z"},
        {"fov_cross_track_deg": 0},
        {"fov_along_track_deg": 180},
        {"cone_half_angle_deg": 90},
        {"conical_resolution": 15},
        {"mount_offset_m": (0, 0)},
        {"mount_roll_deg": np.nan},
    ],
)
def test_invalid_sensor_definitions(kwargs):
    with pytest.raises(ValueError):
        SensorDefinition(**kwargs)


def test_attitude_and_orbit_timebase_mismatch_is_rejected():
    attitude = generate_solution(Project(ProjectConfig(duration_s=1, calculation_dt_s=0.5)))
    with pytest.raises(ValueError, match="one mission timebase"):
        body_to_vvlh_from_attitude_solution(attitude, orbit([0, 1]))


def test_solution_arrays_are_immutable():
    state = orbit([0, 1])
    result = project_sensor_series(state, SensorDefinition(), np.broadcast_to(np.eye(3), (2, 3, 3)))
    with pytest.raises(ValueError):
        result.footprint_center_ecef_m[0, 0] = 0
    with pytest.raises(ValueError):
        result.footprints[0].boundary_ecef_m[0, 0] = 0
