"""Scientific equivalence gates for the vectorized sensor/WGS84 engine."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

import stk_attitude_designer.pointing.fmc_law as fmc_module
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.maneuvers import Axis, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition, OrbitDefinition, OrbitType
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition, SensorGeometryType
from stk_attitude_designer.geometry.sensor_footprint import (
    _project_sensor_series_scalar,
    _sensor_kernel_inputs,
    project_sensor_series,
)
from stk_attitude_designer.geometry.wgs84 import (
    WGS84_A,
    ecef_to_geodetic,
    ecef_to_geodetic_batch,
    geodetic_to_ecef,
    intersect_ray_wgs84,
    intersect_rays_wgs84,
)
from stk_attitude_designer.orbit import KeplerianPropagator
from stk_attitude_designer.pipeline import solve_mission

EPOCH = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def _orbit(times):
    return KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0)
    ).propagate(np.asarray(times, dtype=float), EPOCH)


def _assert_geometry_equal(vector, scalar):
    np.testing.assert_array_equal(vector.valid_center, scalar.valid_center)
    np.testing.assert_allclose(
        vector.footprint_center_ecef_m,
        scalar.footprint_center_ecef_m,
        atol=2e-8,
        rtol=0,
        equal_nan=True,
    )
    np.testing.assert_allclose(
        vector.ground_velocity_ecef_m_s,
        scalar.ground_velocity_ecef_m_s,
        atol=2e-7,
        rtol=0,
        equal_nan=True,
    )
    for name in (
        "ground_speed_m_s",
        "ground_velocity_along_m_s",
        "ground_velocity_cross_m_s",
    ):
        np.testing.assert_allclose(
            getattr(vector, name), getattr(scalar, name), atol=2e-7, rtol=0, equal_nan=True
        )
    assert vector.events == scalar.events
    for actual, reference in zip(vector.footprints, scalar.footprints):
        assert actual.status == reference.status
        assert actual.valid_boundary_count == reference.valid_boundary_count
        np.testing.assert_allclose(actual.sensor_origin_ecef_m, reference.sensor_origin_ecef_m)
        np.testing.assert_allclose(actual.boresight_ray_ecef, reference.boresight_ray_ecef)
        np.testing.assert_allclose(
            actual.boundary_ecef_m, reference.boundary_ecef_m, atol=2e-8, rtol=0
        )
        np.testing.assert_allclose(
            actual.boundary_lat_lon_deg, reference.boundary_lat_lon_deg, atol=2e-12, rtol=0
        )
        np.testing.assert_allclose(
            [actual.swath_width_km, actual.along_track_length_km, actual.area_km2],
            [reference.swath_width_km, reference.along_track_length_km, reference.area_km2],
            atol=2e-8,
            rtol=0,
            equal_nan=True,
        )
        if reference.center is None:
            assert actual.center is None
        else:
            np.testing.assert_allclose(
                actual.center.intercept_ecef,
                reference.center.intercept_ecef,
                atol=2e-8,
                rtol=0,
            )
            np.testing.assert_allclose(
                [
                    actual.center.lat_deg,
                    actual.center.lon_deg,
                    actual.center.slant_range_km,
                    actual.center.off_nadir_deg,
                    actual.center.incidence_deg,
                    actual.center.elevation_deg,
                ],
                [
                    reference.center.lat_deg,
                    reference.center.lon_deg,
                    reference.center.slant_range_km,
                    reference.center.off_nadir_deg,
                    reference.center.incidence_deg,
                    reference.center.elevation_deg,
                ],
                atol=2e-10,
                rtol=0,
            )


def test_batch_geodetic_matches_scalar_across_poles_antimeridian_and_altitudes():
    coordinates = [
        (90, 0, 561000),
        (-90, 0, 100),
        (0, 179.9999, 0),
        (0, -179.9999, 561000),
        (45, -123, 2e6),
        (-70, 30, -400),
    ]
    points = np.array(
        [geodetic_to_ecef(np.deg2rad(lat), np.deg2rad(lon), height) for lat, lon, height in coordinates]
    )
    batch = np.column_stack(ecef_to_geodetic_batch(points))
    scalar = np.array([ecef_to_geodetic(point) for point in points])
    np.testing.assert_allclose(batch, scalar, atol=2e-15, rtol=0)


def test_batch_ray_kernel_matches_scalar_hits_misses_and_tangent():
    radius = WGS84_A + 560000
    horizon = np.arcsin(WGS84_A / radius)
    origins = np.array(
        [
            [radius, 0, 0],
            [radius, 0, 0],
            [radius, 0, 0],
            geodetic_to_ecef(np.deg2rad(45), np.deg2rad(30), 561000),
        ]
    )
    directions = np.array(
        [
            [-1, 0, 0],
            [-np.cos(horizon), np.sin(horizon), 0],
            [1, 0, 0],
            -origins[3],
        ]
    )
    batch = intersect_rays_wgs84(origins, directions)
    scalar = [intersect_ray_wgs84(origin, ray) for origin, ray in zip(origins, directions)]
    np.testing.assert_array_equal(batch.valid, [hit is not None for hit in scalar])
    for index, hit in enumerate(scalar):
        if hit is None:
            assert np.isnan(batch.intercept_ecef[index]).all()
            continue
        np.testing.assert_allclose(batch.intercept_ecef[index], hit.intercept_ecef, atol=1e-8)
        np.testing.assert_allclose(
            [
                batch.lat_deg[index],
                batch.lon_deg[index],
                batch.slant_range_km[index],
                batch.off_nadir_deg[index],
                batch.incidence_deg[index],
                batch.elevation_deg[index],
            ],
            [
                hit.lat_deg,
                hit.lon_deg,
                hit.slant_range_km,
                hit.off_nadir_deg,
                hit.incidence_deg,
                hit.elevation_deg,
            ],
            atol=2e-10,
            rtol=0,
        )


@pytest.mark.parametrize(
    "sensor,angles",
    [
        (SensorDefinition(), [(0, 0), (6, 0), (-6, 0)]),
        (SensorDefinition(mount_pitch_deg=4, mount_offset_m=(1, 2, 3)), [(0, 5), (3, -4)]),
        (SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=10), [(0, 65), (0, 85)]),
        (
            SensorDefinition(
                sensor_type=SensorGeometryType.CONICAL,
                cone_half_angle_deg=8,
                conical_resolution=32,
            ),
            [(0, 0), (6, 3)],
        ),
        (SensorDefinition(enabled=False), [(0, 0), (6, 3)]),
    ],
)
def test_vectorized_series_matches_scalar_for_required_geometry_cases(sensor, angles):
    state = _orbit(np.arange(len(angles), dtype=float))
    attitudes = Rotation.from_euler("xy", angles, degrees=True).as_matrix()
    vector = project_sensor_series(state, sensor, attitudes)
    scalar = _project_sensor_series_scalar(state, sensor, attitudes)
    _assert_geometry_equal(vector, scalar)


def test_vectorized_series_preserves_antimeridian_boundary_order():
    state = _orbit(np.linspace(0, 6000, 121))
    index = int(np.argmin(np.abs(np.abs(state.lon_deg) - 180.0)))
    sliced = _orbit(state.time_s[index : index + 2])
    attitudes = np.broadcast_to(np.eye(3), (2, 3, 3))
    sensor = SensorDefinition(fov_cross_track_deg=10, fov_along_track_deg=10)
    vector = project_sensor_series(sliced, sensor, attitudes)
    scalar = _project_sensor_series_scalar(sliced, sensor, attitudes)
    _assert_geometry_equal(vector, scalar)
    assert np.ptp(vector.footprints[0].boundary_lat_lon_deg[:, 1]) > 350
    np.testing.assert_array_equal(
        np.sign(vector.footprints[0].boundary_lat_lon_deg[:, 1]),
        np.sign(scalar.footprints[0].boundary_lat_lon_deg[:, 1]),
    )


def test_sensor_kernel_invariants_are_cached_by_configuration():
    _sensor_kernel_inputs.cache_clear()
    state = _orbit([0, 1])
    attitudes = np.broadcast_to(np.eye(3), (2, 3, 3))
    sensor = SensorDefinition(mount_roll_deg=2, fov_cross_track_deg=3)
    project_sensor_series(state, sensor, attitudes)
    project_sensor_series(state, sensor, attitudes)
    info = _sensor_kernel_inputs.cache_info()
    assert info.misses == 1
    assert info.hits == 1


def _mission_project(mode: FMCMode) -> Project:
    duration = 10.0
    return Project(
        config=ProjectConfig(duration_s=duration, calculation_dt_s=0.2),
        maneuvers=[
            ScanManeuver(
                "roll",
                axis=Axis.ROLL,
                min_angle_deg=-6,
                max_angle_deg=6,
                duration_s=duration,
                cycles=1,
                profile=ProfileKind.SINUSOIDAL,
                period_s=duration,
            )
        ],
        orbit=OrbitDefinition(
            OrbitType.KEPLERIAN,
            EPOCH,
            keplerian=KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0),
        ),
        sensor=SensorDefinition(),
        fmc=FMCConfig(
            mode=mode,
            slowdown_factor=0.7,
            start_time_s=2,
            end_time_s=8,
            transition_time_s=1,
            max_off_nadir_deg=40,
        ),
        mission_geometry=MissionGeometryConfig(True),
    )


@pytest.mark.parametrize("mode", [FMCMode.OFF, FMCMode.SLOWDOWN, FMCMode.GROUND_LOCK])
def test_full_pipeline_vectorized_and_scalar_results_are_equivalent(monkeypatch, mode):
    project = _mission_project(mode)
    vector = solve_mission(project)
    monkeypatch.setattr(fmc_module, "project_sensor_series", _project_sensor_series_scalar)
    scalar = solve_mission(project)

    _assert_geometry_equal(vector.fmc.nominal_geometry, scalar.fmc.nominal_geometry)
    _assert_geometry_equal(vector.fmc.final_geometry, scalar.fmc.final_geometry)
    for name in (
        "final_body_to_vvlh",
        "residual_ground_speed_m_s",
        "body_rate_rad_s",
        "body_accel_rad_s2",
    ):
        np.testing.assert_allclose(
            getattr(vector.fmc, name), getattr(scalar.fmc, name), atol=2e-7, rtol=0, equal_nan=True
        )
    for name in (
        "body_to_vvlh",
        "quaternion_xyzw",
        "body_rate_rad_s",
        "body_accel_rad_s2",
    ):
        np.testing.assert_allclose(
            getattr(vector.final_attitude, name),
            getattr(scalar.final_attitude, name),
            atol=2e-7,
            rtol=0,
        )
    for name in (
        "body_torque_required_Nm",
        "total_required_torque_Nm",
        "wheel_torque_Nm",
        "wheel_momentum_Nms",
        "wheel_speed_rpm",
        "off_nadir_deg",
    ):
        np.testing.assert_allclose(
            getattr(vector.adcs, name), getattr(scalar.adcs, name), atol=2e-7, rtol=0
        )
