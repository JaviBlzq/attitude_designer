"""Phase 4 vector FMC, composition, transitions and ground-motion diagnostics."""

from datetime import datetime, timezone

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode, GeometryFeasibility
from stk_attitude_designer.domain.maneuvers import Axis, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.geometry.wgs84 import WGS84_A
from stk_attitude_designer.orbit import KeplerianPropagator
from stk_attitude_designer.pointing import FMCLaw, ProgrammedAttitudeLaw
from stk_attitude_designer.pointing.composer import (
    compose_programmed_correction,
    minimal_active_rotation,
)
from stk_attitude_designer.pointing.fmc_law import effective_slowdown, quintic_blend

EPOCH = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def mission(duration=60.0, step=0.1):
    times = np.arange(0, duration + step / 2, step)
    return KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0)
    ).propagate(times, EPOCH)


def identity_attitudes(orbit):
    return np.broadcast_to(np.eye(3), (len(orbit.time_s), 3, 3))


def slowdown_config(value=0.7):
    return FMCConfig(
        mode=FMCMode.SLOWDOWN_FACTOR,
        slowdown_factor=value,
        start_time_s=15,
        end_time_s=45,
        transition_time_s=3,
        max_off_nadir_deg=40,
    )


def solve_identity(config=None, orbit=None, sensor=None):
    state = mission() if orbit is None else orbit
    law = FMCLaw(
        SensorDefinition() if sensor is None else sensor,
        identity_attitudes(state),
        slowdown_config() if config is None else config,
    )
    return state, law.solve(state)


@pytest.mark.parametrize(
    "config",
    [
        FMCConfig(enabled=False, start_time_s=15, end_time_s=45, transition_time_s=3),
        FMCConfig(mode=FMCMode.OFF, start_time_s=15, end_time_s=45, transition_time_s=3),
        slowdown_config(0.0),
    ],
)
def test_off_and_zero_slowdown_are_bitwise_nominal(config):
    orbit, result = solve_identity(config)
    np.testing.assert_array_equal(result.final_body_to_vvlh, identity_attitudes(orbit))
    np.testing.assert_array_equal(
        result.final_geometry.footprint_center_ecef_m,
        result.nominal_geometry.footprint_center_ecef_m,
    )
    np.testing.assert_array_equal(result.body_rate_rad_s, result.nominal_body_rate_rad_s)
    np.testing.assert_array_equal(result.body_accel_rad_s2, result.nominal_body_accel_rad_s2)
    np.testing.assert_array_equal(result.residual_ground_speed_m_s, 0)
    assert result.geometry_feasibility == GeometryFeasibility.PASS


def test_slowdown_70_percent_uses_footprint_along_track_motion():
    orbit, result = solve_identity()
    hold = (orbit.time_s >= 18.2) & (orbit.time_s <= 41.8)
    window = (orbit.time_s >= 15) & (orbit.time_s <= 45)
    ratio = result.achieved_along_speed_m_s[hold] / result.nominal_along_speed_m_s[hold]
    assert np.nanmedian(ratio) == pytest.approx(0.30, abs=0.01)
    assert np.nanmedian(result.achieved_ground_speed_m_s[hold]) == pytest.approx(2106, abs=30)
    assert np.nanmax(result.residual_ground_speed_m_s[hold]) < 1e-5
    assert -0.560 <= np.rad2deg(np.median(result.body_rate_rad_s[hold, 1])) <= -0.525
    assert np.max(np.abs(result.body_accel_rad_s2[window, 1])) <= 0.0075
    assert result.geometry_feasibility == GeometryFeasibility.PASS


def test_slowdown_near_one_reduces_along_track_without_ground_lock_mode():
    orbit, result = solve_identity(slowdown_config(0.98))
    hold = (orbit.time_s >= 18.2) & (orbit.time_s <= 41.8)
    ratio = result.achieved_along_speed_m_s[hold] / result.nominal_along_speed_m_s[hold]
    assert np.nanmedian(ratio) == pytest.approx(0.02, abs=0.005)
    assert result.lock_point_ecef_m is None


def test_ground_lock_captures_activation_point_and_holds_it_below_tolerance():
    state = mission(duration=40)
    config = FMCConfig(
        mode=FMCMode.GROUND_LOCK,
        start_time_s=10,
        end_time_s=30,
        transition_time_s=2.5,
        max_off_nadir_deg=40,
    )
    _, result = solve_identity(
        config, state, SensorDefinition(fov_cross_track_deg=5, fov_along_track_deg=5)
    )
    activation = np.flatnonzero(state.time_s == 10)[0]
    np.testing.assert_allclose(
        result.lock_point_ecef_m,
        result.nominal_geometry.footprint_center_ecef_m[activation],
        atol=0,
        rtol=0,
    )
    dwell = (state.time_s >= 12.7) & (state.time_s <= 27.3)
    points = result.final_geometry.footprint_center_ecef_m[dwell]
    assert np.max(np.linalg.norm(points - result.lock_point_ecef_m, axis=1)) < 0.1
    assert np.nanmax(result.achieved_ground_speed_m_s[dwell]) < 0.01
    assert np.nanmax(result.residual_ground_speed_m_s[dwell]) < 0.01
    assert -0.790 <= np.rad2deg(np.median(result.body_rate_rad_s[dwell, 1])) <= -0.755
    assert result.geometry_feasibility == GeometryFeasibility.PASS


def test_ground_lock_is_not_external_target_tracking():
    fields = FMCConfig.__dataclass_fields__
    assert not any("lat" in name or "lon" in name or "target" in name for name in fields)
    _, result = solve_identity(
        FMCConfig(
            mode=FMCMode.GROUND_LOCK,
            start_time_s=15,
            end_time_s=45,
            transition_time_s=3,
            max_off_nadir_deg=40,
        )
    )
    assert result.lock_point_ecef_m is not None


def test_quintic_effective_slowdown_boundaries_and_c2_shape():
    config = slowdown_config()
    times = np.array([14.0, 15.0, 16.5, 18.0, 42.0, 43.5, 45.0, 46.0])
    np.testing.assert_allclose(
        effective_slowdown(times, config),
        [0, 0, 0.35, 0.7, 0.7, 0.35, 0, 0],
        atol=1e-15,
        rtol=0,
    )
    epsilon = 1e-4
    assert quintic_blend(epsilon) < 2e-11
    assert 1 - quintic_blend(1 - epsilon) < 2e-11
    assert quintic_blend(0) == 0
    assert quintic_blend(1) == 1


def test_entry_exit_is_continuous_and_release_recovers_nominal_rate():
    orbit, result = solve_identity()
    correction_vector = Rotation.from_matrix(result.correction_body.copy()).as_rotvec()
    start = np.flatnonzero(orbit.time_s == 15)[0]
    np.testing.assert_allclose(result.correction_body[start], np.eye(3), atol=2e-12, rtol=0)
    assert np.linalg.norm(correction_vector[start + 1]) < 1e-3
    for instant in (15, 45):
        index = np.flatnonzero(orbit.time_s == instant)[0]
        increments = Rotation.from_matrix(
            np.swapaxes(result.correction_body[index - 1 : index + 1], 1, 2)
            @ result.correction_body[index : index + 2]
        ).magnitude()
        assert np.max(increments) < 1e-5
    # The physical release retains accumulated ground-track lag; it restores
    # nominal speed instead of catching up that distance during the 3 s ramp.
    end = np.flatnonzero(orbit.time_s == 45)[0]
    assert np.linalg.norm(correction_vector[end]) > 0.1
    after = orbit.time_s >= 45.2
    assert (
        np.max(
            np.linalg.norm(
                result.body_rate_rad_s[after] - result.nominal_body_rate_rad_s[after], axis=1
            )
        )
        < 2e-5
    )
    assert np.all(np.isfinite(result.body_rate_rad_s))
    assert np.all(np.isfinite(result.body_accel_rad_s2))


def test_body_rate_contains_orbital_motion_and_off_matches_nominal():
    orbit, result = solve_identity(
        FMCConfig(mode=FMCMode.OFF, start_time_s=15, end_time_s=45, transition_time_s=3)
    )
    assert np.nanmedian(np.linalg.norm(result.body_rate_rad_s, axis=1)) > 1e-3
    np.testing.assert_array_equal(result.body_rate_rad_s, result.nominal_body_rate_rad_s)
    # It is physical approximate TEME-inertial rate, not zero Body-to-VVLH relative rate.
    np.testing.assert_allclose(result.final_body_to_vvlh, identity_attitudes(orbit), atol=0, rtol=0)


def test_off_mode_still_reports_invalid_nominal_geometry():
    orbit = mission(duration=20)
    programmed = np.broadcast_to(
        Rotation.from_euler("y", 85, degrees=True).as_matrix(),
        (len(orbit.time_s), 3, 3),
    )
    config = FMCConfig(
        mode=FMCMode.OFF,
        start_time_s=5,
        end_time_s=15,
        transition_time_s=2,
    )
    result = FMCLaw(SensorDefinition(), programmed, config).solve(orbit)
    assert result.geometry_feasibility == GeometryFeasibility.FAIL
    assert any(event.code == "BORESIGHT_OFF_EARTH" for event in result.events)


def roll_scan_solution():
    project = Project(
        ProjectConfig(duration_s=60, calculation_dt_s=0.1),
        maneuvers=[
            ScanManeuver(
                "roll",
                axis=Axis.ROLL,
                min_angle_deg=-6,
                max_angle_deg=6,
                duration_s=60,
                cycles=6,
                profile=ProfileKind.SINUSOIDAL,
                period_s=10,
            )
        ],
    )
    attitude = generate_solution(project)
    state = mission()
    programmed = ProgrammedAttitudeLaw(attitude).evaluate(state)
    return attitude, state, programmed


def test_roll_scan_plus_slowdown_preserves_roll_and_cross_track_sweep():
    attitude, orbit, programmed = roll_scan_solution()
    result = FMCLaw(SensorDefinition(), programmed, slowdown_config()).solve(orbit)
    euler = Rotation.from_matrix(result.final_body_to_vvlh.copy()).as_euler("zyx", degrees=True)
    assert np.max(np.abs(euler[:, 2] - attitude.roll_deg)) < 0.05
    assert 5.95 <= np.max(np.abs(euler[:, 2])) <= 6.05
    hold = (orbit.time_s >= 18.2) & (orbit.time_s <= 41.8)
    ratio = result.achieved_along_speed_m_s[hold] / result.nominal_along_speed_m_s[hold]
    assert np.nanmedian(ratio) == pytest.approx(0.30, abs=0.01)
    nominal_cross = result.nominal_geometry.ground_velocity_cross_m_s[hold]
    achieved_cross = result.final_geometry.ground_velocity_cross_m_s[hold]
    assert np.nanmax(np.abs(achieved_cross - nominal_cross)) < 0.02 * np.nanmax(
        np.abs(nominal_cross)
    )


def test_roll_scan_plus_ground_lock_prioritizes_fixed_center_and_reports_conflict():
    _, orbit, programmed = roll_scan_solution()
    config = FMCConfig(
        mode=FMCMode.GROUND_LOCK,
        start_time_s=15,
        end_time_s=45,
        transition_time_s=3,
        max_off_nadir_deg=40,
    )
    result = FMCLaw(SensorDefinition(), programmed, config).solve(orbit)
    dwell = (orbit.time_s >= 18.2) & (orbit.time_s <= 41.8)
    points = result.final_geometry.footprint_center_ecef_m[dwell]
    assert np.max(np.linalg.norm(points - result.lock_point_ecef_m, axis=1)) < 0.1
    assert result.geometry_feasibility == GeometryFeasibility.WARNING
    assert any(event.code == "GROUND_LOCK_SUPPRESSES_FOOTPRINT_SCAN" for event in result.events)
    # Proper rotations solve the conflicting center constraint; no Euler-angle
    # addition is used to pretend that a moving Roll footprint is stationary.
    np.testing.assert_allclose(
        result.final_body_to_vvlh,
        programmed @ result.correction_body,
        atol=1e-14,
        rtol=0,
    )


def test_combined_axes_composition_matches_direct_matrix_product():
    orbit = mission(duration=20)
    t = orbit.time_s
    angles = np.column_stack((2 * np.sin(t / 3), 3 * np.cos(t / 4), 4 * np.sin(t / 5)))
    programmed = Rotation.from_euler("zyx", angles, degrees=True).as_matrix()
    config = FMCConfig(
        start_time_s=5,
        end_time_s=15,
        transition_time_s=2,
        slowdown_factor=0.5,
        max_off_nadir_deg=40,
    )
    result = FMCLaw(SensorDefinition(), programmed, config).solve(orbit)
    direct = programmed @ result.correction_body
    np.testing.assert_allclose(result.final_body_to_vvlh, direct, atol=1e-14, rtol=0)
    assert result.geometry_feasibility == GeometryFeasibility.PASS


def test_noncommuting_solution_is_not_euler_component_addition():
    orbit = mission(duration=20)
    programmed = np.broadcast_to(
        Rotation.from_euler("zyx", [12, -7, 9], degrees=True).as_matrix(),
        (len(orbit.time_s), 3, 3),
    )
    config = FMCConfig(
        start_time_s=5,
        end_time_s=15,
        transition_time_s=2,
        slowdown_factor=0.5,
        max_off_nadir_deg=40,
    )
    result = FMCLaw(SensorDefinition(), programmed, config).solve(orbit)
    index = np.flatnonzero(orbit.time_s == 10)[0]
    correction_vector_deg = np.rad2deg(
        Rotation.from_matrix(result.correction_body[index].copy()).as_rotvec()
    )
    naive = Rotation.from_euler(
        "zyx", np.array([12, -7, 9]) + correction_vector_deg, degrees=True
    ).as_matrix()
    assert np.linalg.norm(result.final_body_to_vvlh[index] - naive) > 1e-3


def test_minimal_rotation_and_composer_are_exact_for_antipodal_and_general_vectors():
    for target in ([0.2, -0.3, 0.9327379053], [0, 0, -1]):
        target = np.asarray(target, dtype=float)
        target /= np.linalg.norm(target)
        correction = minimal_active_rotation(np.array([0.0, 0.0, 1.0]), target)
        np.testing.assert_allclose(correction @ [0, 0, 1], target, atol=1e-12, rtol=0)
        np.testing.assert_allclose(correction @ correction.T, np.eye(3), atol=1e-14, rtol=0)
    programmed = Rotation.from_euler("zyx", [12, -7, 9], degrees=True).as_matrix()
    correction = Rotation.from_euler("yx", [4, 2], degrees=True).as_matrix()
    np.testing.assert_allclose(
        compose_programmed_correction(programmed, correction),
        programmed @ correction,
        atol=0,
        rtol=0,
    )


def test_invalid_ground_lock_initialization_returns_structured_failure():
    orbit = mission(duration=20)
    programmed = np.broadcast_to(
        Rotation.from_euler("y", 85, degrees=True).as_matrix(),
        (len(orbit.time_s), 3, 3),
    )
    config = FMCConfig(
        mode=FMCMode.GROUND_LOCK,
        start_time_s=5,
        end_time_s=15,
        transition_time_s=2,
        max_off_nadir_deg=90,
    )
    result = FMCLaw(SensorDefinition(), programmed, config).solve(orbit)
    assert result.geometry_feasibility == GeometryFeasibility.FAIL
    assert any(event.code == "FMC_INITIALIZATION_INVALID" for event in result.events)
    np.testing.assert_array_equal(result.final_body_to_vvlh, programmed)


def test_geometry_limit_failure_is_explicit_not_fake_adcs_feasibility():
    config = FMCConfig(
        start_time_s=15,
        end_time_s=45,
        transition_time_s=3,
        slowdown_factor=0.7,
        max_off_nadir_deg=1,
    )
    _, result = solve_identity(config)
    assert result.geometry_feasibility == GeometryFeasibility.FAIL
    assert any(event.code == "FMC_OFF_NADIR_LIMIT" for event in result.events)
    assert not hasattr(result, "adcs_feasibility")


def test_solver_rejects_missing_boundaries_and_window_past_mission():
    orbit = mission(duration=20, step=0.3)
    with pytest.raises(ValueError, match="boundaries"):
        FMCLaw(
            SensorDefinition(),
            identity_attitudes(orbit),
            FMCConfig(start_time_s=5, end_time_s=15, transition_time_s=2),
        ).solve(orbit)
    short = mission(duration=20)
    with pytest.raises(ValueError, match="beyond"):
        FMCLaw(SensorDefinition(), identity_attitudes(short), slowdown_config()).solve(short)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"slowdown_factor": -0.1},
        {"slowdown_factor": 1.1},
        {"start_time_s": -1},
        {"start_time_s": 10, "end_time_s": 10},
        {"start_time_s": 10, "end_time_s": 20, "transition_time_s": 6},
        {"point_tolerance_m": 0},
        {"max_off_nadir_deg": np.nan},
    ],
)
def test_invalid_fmc_configuration(kwargs):
    with pytest.raises(ValueError):
        FMCConfig(**kwargs)


def test_fmc_configuration_rejects_non_enum_mode():
    with pytest.raises(TypeError):
        FMCConfig(mode="unsupported")


def test_config_project_roundtrip_and_legacy_absence():
    config = slowdown_config()
    assert config.to_dict()["mode"] == "slowdown"
    assert FMCConfig.from_dict(config.to_dict()) == config
    assert FMCConfig.from_dict({**config.to_dict(), "mode": "slowdown"}).mode == FMCMode.SLOWDOWN
    assert (
        FMCConfig.from_dict({**config.to_dict(), "mode": "slowdown_factor"}).mode
        == FMCMode.SLOWDOWN
    )
    assert Project.from_dict(Project(fmc=config).to_dict()).fmc == config
    legacy = Project().to_dict()
    assert "fmc" not in legacy
    assert Project.from_dict(legacy).fmc is None


def test_fmc_result_arrays_are_immutable_and_evaluate_caches_result():
    orbit = mission()
    law = FMCLaw(SensorDefinition(), identity_attitudes(orbit), slowdown_config())
    evaluated = law.evaluate(orbit)
    np.testing.assert_array_equal(evaluated, law.last_result.final_body_to_vvlh)
    with pytest.raises(ValueError):
        law.last_result.body_rate_rad_s[0, 0] = 0
