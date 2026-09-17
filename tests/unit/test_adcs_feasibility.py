"""Phase 5 full-law actuator feasibility and bounded slowdown search regressions."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from stk_attitude_designer.adcs.allocation import allocation_matrix
from stk_attitude_designer.adcs.analysis import analyze_adcs
from stk_attitude_designer.adcs.config import AdcsConfig
from stk_attitude_designer.adcs.feasibility import analyze_fmc_feasibility, analyze_project_fmc
from stk_attitude_designer.adcs.inertia import SpacecraftInertia
from stk_attitude_designer.adcs.kinematics_input import AdcsKinematics
from stk_attitude_designer.adcs.optimizer import maximum_feasible_slowdown, SlowdownSearchStatus
from stk_attitude_designer.adcs.solution import AdcsEventType
from stk_attitude_designer.adcs.wheel_config import WheelGeometry, orthogonal_three_wheels
from stk_attitude_designer.adcs.wheel_dynamics import integrate_wheel_states
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode, GeometryFeasibility as Status
from stk_attitude_designer.domain.limits import AttitudeLimits, LimitSetting
from stk_attitude_designer.domain.maneuvers import Axis, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.geometry.wgs84 import WGS84_A
from stk_attitude_designer.orbit import KeplerianPropagator
from stk_attitude_designer.pointing import FMCLaw, ProgrammedAttitudeLaw


def hardware(torque=0.3, momentum=10, rpm=100000):
    config = AdcsConfig(inertia=SpacecraftInertia(4, 5, 3))
    config.set_wheel_geometry(WheelGeometry.PYRAMID)
    for wheel in config.wheels:
        wheel.max_torque_Nm = torque
        wheel.max_momentum_Nms = momentum
        wheel.max_speed_rpm = rpm
    config.payload.enabled = False
    return config


@pytest.fixture(scope="module")
def scene():
    times = np.arange(0, 60.01, 0.1)
    orbit = KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0)
    ).propagate(times, datetime(2026, 1, 1, 12, tzinfo=timezone.utc))
    config = FMCConfig(start_time_s=15, end_time_s=45, transition_time_s=3, max_off_nadir_deg=40)
    sensor = SensorDefinition()
    return orbit, np.broadcast_to(np.eye(3), (len(times), 3, 3)), sensor, config


@pytest.fixture(scope="module")
def nominal_fmc(scene):
    orbit, matrices, sensor, config = scene
    return FMCLaw(sensor, matrices, config).solve(orbit)


@pytest.fixture(scope="module")
def roll_fmc(scene):
    orbit, _, sensor, config = scene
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
    return FMCLaw(sensor, ProgrammedAttitudeLaw(attitude).evaluate(orbit), config).solve(orbit)


def test_final_roll_fmc_flows_through_real_dynamics_and_allocation(roll_fmc):
    config = hardware()
    result = analyze_fmc_feasibility(roll_fmc, config)
    assert result.geometry_status == result.adcs_status == result.combined_status == Status.PASS
    assert result.achieved_s == pytest.approx(0.7, abs=0.01)
    assert result.residual_ground_speed_m_s < 1e-5
    omega, alpha = roll_fmc.body_rate_rad_s, roll_fmc.body_accel_rad_s2
    inertia = config.effective_inertia().matrix()
    expected = alpha @ inertia.T + np.cross(omega, omega @ inertia.T)
    np.testing.assert_allclose(result.adcs.body_torque_required_Nm, expected, atol=1e-15)
    matrix, _ = allocation_matrix(config.wheels)
    np.testing.assert_allclose(-result.adcs.wheel_torque_Nm @ matrix.T, expected, atol=1e-14)
    h, rpm, _, _ = integrate_wheel_states(
        result.adcs.time_s, result.adcs.wheel_torque_Nm, config.wheels
    )
    np.testing.assert_array_equal(result.adcs.wheel_momentum_Nms, h)
    np.testing.assert_array_equal(result.adcs.wheel_speed_rpm, rpm)
    np.testing.assert_array_equal(result.adcs.time_s, roll_fmc.final_geometry.orbit.time_s)
    assert result.limiting_constraint["wheel"] in result.adcs.wheel_names
    assert result.limiting_constraint["time_s"] >= 0
    euler = Rotation.from_matrix(roll_fmc.final_body_to_vvlh.copy()).as_euler("zyx", degrees=True)
    assert np.max(np.abs(euler[:, 2])) == pytest.approx(6, abs=0.05)


def test_small_large_wheel_pair_and_spec_50mnm_roll_failure(roll_fmc):
    small = analyze_fmc_feasibility(roll_fmc, hardware(torque=0.05))
    large = analyze_fmc_feasibility(roll_fmc, hardware(torque=0.3))
    assert small.geometry_status == large.geometry_status == Status.PASS
    assert small.adcs_status == small.combined_status == Status.FAIL
    assert large.adcs_status == large.combined_status == Status.PASS
    assert small.limiting_constraint["category"] == "RW Torque"
    assert small.worst_torque_usage > 1
    assert any(e.type == AdcsEventType.WHEEL_TORQUE_SATURATION for e in small.adcs.events)
    np.testing.assert_array_equal(
        small.adcs.body_torque_required_Nm, large.adcs.body_torque_required_Nm
    )


def test_warning_threshold_and_no_project_mutation(nominal_fmc):
    config = hardware()
    base = analyze_fmc_feasibility(nominal_fmc, config)
    peak = max(w["peak_torque_Nm"] for w in base.adcs.summary_metrics["per_wheel"])
    for wheel in config.wheels:
        wheel.max_torque_Nm = peak / 0.9
    before = config.to_dict()
    marginal = analyze_fmc_feasibility(nominal_fmc, config)
    assert marginal.adcs_status == marginal.combined_status == Status.WARNING
    assert marginal.worst_torque_usage == pytest.approx(0.9)
    assert config.to_dict() == before


def test_momentum_saturation_despite_feasible_torque(nominal_fmc):
    config = hardware(torque=1, momentum=0.01)
    result = analyze_fmc_feasibility(nominal_fmc, config)
    assert result.worst_torque_usage < 1 and result.worst_momentum_usage > 1
    assert result.adcs_status == Status.FAIL
    assert result.limiting_constraint["category"] == "RW Momentum"
    assert any(e.type == AdcsEventType.WHEEL_MOMENTUM_SATURATION for e in result.adcs.events)


def test_initial_rpm_changes_feasibility_with_same_torque(nominal_fmc):
    config = hardware(rpm=2000)
    zero = analyze_fmc_feasibility(nominal_fmc, config)
    assert zero.adcs_status == Status.PASS
    index = np.unravel_index(
        np.argmax(np.abs(zero.adcs.wheel_speed_rpm)), zero.adcs.wheel_speed_rpm.shape
    )
    config.wheels[index[1]].initial_speed_rpm = np.sign(zero.adcs.wheel_speed_rpm[index]) * 1950
    biased = analyze_fmc_feasibility(nominal_fmc, config)
    assert biased.worst_torque_usage < 1 and biased.worst_momentum_usage < 1
    assert biased.worst_rpm_usage > 1 and biased.adcs_status == Status.FAIL
    assert biased.limiting_constraint["category"] == "RW Speed"
    assert biased.adcs.wheel_speed_rpm[0, index[1]] == pytest.approx(
        config.wheels[index[1]].initial_speed_rpm
    )
    np.testing.assert_array_equal(zero.adcs.wheel_torque_Nm, biased.adcs.wheel_torque_Nm)
    per_wheel = biased.adcs.summary_metrics["per_wheel"][index[1]]
    assert per_wheel["min_signed_rpm"] <= per_wheel["max_signed_rpm"]


def test_project_wheel_failure_and_cant_recompute_all_feasibility(roll_fmc):
    limits = AttitudeLimits(
        max_body_rate_deg_s=LimitSetting(False, 5), max_body_accel_deg_s2=LimitSetting(False, 1)
    )
    project = Project(adcs=hardware(), limits=limits)
    first = analyze_project_fmc(project, roll_fmc)
    project.adcs.set_pyramid_cant_angle(30)
    changed = analyze_project_fmc(project, roll_fmc)
    assert (
        first.wheel_configuration["wheel_axis_matrix"]
        != changed.wheel_configuration["wheel_axis_matrix"]
    )
    assert first.worst_torque_usage != changed.worst_torque_usage
    project.adcs.wheels[0].enabled = False
    failed = analyze_project_fmc(project, roll_fmc)
    assert failed.wheel_configuration["rank"] == 3
    assert failed.wheel_configuration["active_wheel_count"] == 3
    assert np.all(failed.adcs.wheel_torque_Nm[:, 0] == 0)
    assert failed.worst_torque_usage != changed.worst_torque_usage
    project.adcs.wheels[1].enabled = False
    loss = analyze_project_fmc(project, roll_fmc)
    assert loss.adcs_status == loss.combined_status == Status.FAIL
    assert loss.limiting_constraint["name"] == "CONTROLLABILITY_LOSS"


def test_disturbance_load_causes_late_momentum_saturation(nominal_fmc):
    config = hardware(torque=1, momentum=0.15)
    quiet = analyze_fmc_feasibility(nominal_fmc, config)
    assert quiet.adcs_status == Status.PASS
    config.disturbance.enabled = True
    config.disturbance.constant_Nm = [0.01, 0, 0]
    disturbed = analyze_fmc_feasibility(nominal_fmc, config)
    assert disturbed.worst_torque_usage < 1 and disturbed.worst_momentum_usage > 1
    assert disturbed.limiting_constraint["category"] == "RW Momentum"
    assert disturbed.limiting_constraint["time_s"] > 30
    np.testing.assert_allclose(
        disturbed.adcs.total_required_torque_Nm - quiet.adcs.total_required_torque_Nm,
        np.broadcast_to([0.01, 0, 0], quiet.adcs.total_required_torque_Nm.shape),
        atol=1e-15,
    )


def test_long_fmc_window_accumulates_momentum_without_reset(scene):
    _, _, sensor, config = scene
    time = np.arange(0, 300.1, 0.5)
    orbit = KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0)
    ).propagate(time, datetime(2026, 1, 1, 12, tzinfo=timezone.utc))
    matrices = np.broadcast_to(np.eye(3), (len(time), 3, 3))
    fmc = FMCLaw(sensor, matrices, replace(config, slowdown_factor=0.1, end_time_s=285)).solve(
        orbit
    )
    config = hardware(torque=1, momentum=0.15)
    config.disturbance.enabled = True
    config.disturbance.constant_Nm = [0.003, 0, 0]
    config.wheels[0].initial_speed_rpm = -100
    result = analyze_fmc_feasibility(fmc, config)
    assert result.geometry_status == Status.PASS
    assert result.worst_torque_usage < 1 and result.worst_momentum_usage > 1
    assert result.limiting_constraint["category"] == "RW Momentum"
    assert result.limiting_constraint["time_s"] > 200
    initial = -0.001 * 100 * 2 * np.pi / 60
    assert result.adcs.wheel_momentum_Nms[0, 0] == pytest.approx(initial)
    start = np.flatnonzero(time == 15)[0]
    assert result.adcs.wheel_momentum_Nms[start, 0] < initial


@pytest.mark.parametrize(
    "field,category",
    [
        ("max_body_rate_deg_s", "Body Rate"),
        ("max_body_accel_deg_s2", "Body Acceleration"),
        ("max_body_jerk_deg_s3", "Body Jerk"),
    ],
)
def test_body_limits_add_to_wheel_constraints(nominal_fmc, field, category):
    limits = AttitudeLimits()
    for name in limits.__dataclass_fields__:
        setattr(limits, name, LimitSetting(False, 100))
    setattr(limits, field, LimitSetting(True, 1e-6))
    result = analyze_fmc_feasibility(nominal_fmc, hardware(), limits)
    assert result.adcs_status == Status.FAIL
    assert result.limiting_constraint["category"] == category


def test_invalid_geometry_dominates_large_wheels(scene):
    orbit, matrices, sensor, config = scene
    config = replace(config, max_off_nadir_deg=1)
    fmc = FMCLaw(sensor, matrices, config).solve(orbit)
    result = analyze_fmc_feasibility(fmc, hardware(torque=10))
    assert result.geometry_status == result.combined_status == Status.FAIL
    assert result.adcs_status == Status.PASS
    assert result.limiting_constraint["category"] == "Geometry"


def test_ground_lock_pass_fail_preserves_requested_law(scene):
    orbit, matrices, sensor, config = scene
    fmc = FMCLaw(sensor, matrices, replace(config, mode=FMCMode.GROUND_LOCK)).solve(orbit)
    small = analyze_fmc_feasibility(fmc, hardware(torque=0.001))
    large = analyze_fmc_feasibility(fmc, hardware(torque=1))
    assert small.geometry_status == large.geometry_status == Status.PASS
    assert small.combined_status == Status.FAIL and large.combined_status == Status.PASS
    assert large.achieved_ground_speed_m_s < 0.01
    assert small.fmc is large.fmc


def test_si_adapter_analytical_torque_and_nonuniform_integration():
    time = np.array([0, 0.5, 2, 100.0])
    config = AdcsConfig(inertia=SpacecraftInertia(10, 10, 10), wheels=orthogonal_three_wheels())
    omega = np.zeros((4, 3))
    alpha = np.broadcast_to([0.1, 0, 0], (4, 3))
    result = analyze_adcs(AdcsKinematics(time, omega, alpha, np.zeros(4)), config)
    np.testing.assert_allclose(result.body_torque_required_Nm, np.broadcast_to([1, 0, 0], (4, 3)))
    np.testing.assert_allclose(result.wheel_torque_Nm, np.broadcast_to([-1, 0, 0], (4, 3)))
    h, rpm, _, _ = integrate_wheel_states(time, np.full((4, 3), 0.01), config.wheels)
    np.testing.assert_allclose(h[-1], 1)
    np.testing.assert_allclose(rpm[-1], 1 / 0.001 * 60 / (2 * np.pi))


def test_legacy_v3_engine_is_numerically_identical_to_kinematics_adapter():
    attitude = generate_solution(
        Project(
            ProjectConfig(duration_s=10, calculation_dt_s=0.2),
            maneuvers=[
                ScanManeuver(
                    "legacy roll",
                    axis=Axis.ROLL,
                    min_angle_deg=-1,
                    max_angle_deg=1,
                    duration_s=10,
                    cycles=1,
                    profile=ProfileKind.SINUSOIDAL,
                    period_s=10,
                )
            ],
        )
    )
    config = hardware()
    legacy = analyze_adcs(attitude, config)
    adapted = analyze_adcs(
        AdcsKinematics(
            attitude.time_s,
            np.deg2rad(attitude.body_rate_deg_s),
            np.deg2rad(attitude.body_accel_deg_s2),
            legacy.off_nadir_deg,
            attitude.events,
        ),
        config,
    )
    for name in (
        "body_torque_required_Nm",
        "wheel_torque_Nm",
        "wheel_momentum_Nms",
        "wheel_speed_rpm",
        "torque_margin",
    ):
        np.testing.assert_allclose(
            getattr(legacy, name), getattr(adapted, name), atol=1e-12, rtol=1e-14
        )


@pytest.fixture(scope="module")
def search_scene(scene):
    orbit, _, sensor, config = scene
    # Propagate directly on a coarser common grid; keep every ramp boundary exact.
    times = np.arange(0, 60.1, 0.5)
    state = KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0)
    ).propagate(times, orbit.datetime_utc[0])
    return state, np.broadcast_to(np.eye(3), (len(times), 3, 3)), sensor, config


def test_search_s1_shortcut_keeps_ground_lock_separate(search_scene):
    result = maximum_feasible_slowdown(*search_scene, hardware(torque=1))
    assert result.status == SlowdownSearchStatus.FULL_SLOWDOWN_FEASIBLE
    assert result.max_feasible_s == 1 and result.ground_lock_meets_margin
    assert result.requested.requested_s == 0.7


def test_search_calibrated_boundary_real_pipeline_bisection_and_grid(search_scene):
    orbit, matrices, sensor, config = search_scene
    wheels = hardware()
    reference = analyze_fmc_feasibility(
        FMCLaw(sensor, matrices, replace(config, slowdown_factor=0.55)).solve(orbit), wheels
    )
    peak = reference.adcs.summary_metrics["peak_wheel_torque_Nm"]
    for wheel in wheels.wheels:
        wheel.max_torque_Nm = peak / 0.85
    bisect = maximum_feasible_slowdown(*search_scene, wheels, assume_monotonic=True, tolerance=0.01)
    assert bisect.status == SlowdownSearchStatus.BISECTION_CONVERGED
    assert 0.54 <= bisect.max_feasible_s <= 0.55 + 1e-10
    assert bisect.bracket[1] - bisect.bracket[0] <= 0.01
    assert bisect.boundary.worst_torque_usage <= 0.85 + 1e-12
    assert bisect.boundary.limiting_constraint["category"] == "RW Torque"
    grid = maximum_feasible_slowdown(*search_scene, wheels, tolerance=0.05)
    assert grid.status == SlowdownSearchStatus.GRID_RESOLVED
    assert grid.max_feasible_s == pytest.approx(0.55, abs=0.05)
    assert not grid.ground_lock_meets_margin
    limited = maximum_feasible_slowdown(
        *search_scene, wheels, assume_monotonic=True, tolerance=0.0001, max_iterations=1
    )
    assert limited.status == SlowdownSearchStatus.EVALUATION_LIMIT
    assert limited.boundary.worst_torque_usage <= 0.85 + 1e-12


def test_search_detects_nonmonotonic_bias_and_uses_grid(search_scene):
    config = hardware(momentum=0.03)
    config.wheels[0].initial_speed_rpm = -0.015 / 0.001 * 60 / (2 * np.pi)
    result = maximum_feasible_slowdown(*search_scene, config, assume_monotonic=True, tolerance=0.1)
    assert result.status == SlowdownSearchStatus.GRID_RESOLVED
    assert "probe check failed" in result.method
    assert result.boundary.worst_momentum_usage <= 0.85 + 1e-12
    assert result.max_feasible_s < 1


def test_geometry_boundary_forces_grid_and_does_not_rewrite_request(search_scene):
    orbit, matrices, sensor, config = search_scene
    config = replace(config, max_off_nadir_deg=3)
    result = maximum_feasible_slowdown(
        orbit, matrices, sensor, config, hardware(), assume_monotonic=True, tolerance=0.1
    )
    assert result.requested.geometry_status == Status.FAIL
    assert result.requested.requested_s == 0.7
    assert result.status == SlowdownSearchStatus.GRID_RESOLVED
    assert result.boundary.geometry_status == Status.PASS
    assert result.limiting_constraint["category"] == "Geometry"
    assert result.max_feasible_s < 0.7


def test_search_nominal_infeasible_rank_loss_and_budget(search_scene):
    config = hardware()
    config.wheels[0].initial_speed_rpm = 2 * config.wheels[0].max_speed_rpm
    result = maximum_feasible_slowdown(*search_scene, config)
    assert result.status == SlowdownSearchStatus.NOMINAL_INFEASIBLE
    assert result.max_feasible_s is None
    config = hardware(torque=0.0001)
    limited = maximum_feasible_slowdown(*search_scene, config, max_evaluations=4)
    assert limited.status == SlowdownSearchStatus.EVALUATION_LIMIT
    assert limited.evaluations == 4
    config.wheels[0].enabled = config.wheels[1].enabled = False
    loss = maximum_feasible_slowdown(*search_scene, config)
    assert loss.status == SlowdownSearchStatus.CONTROLLABILITY_LOSS


def test_search_invalid_initial_geometry_and_input_validation(search_scene):
    orbit, _, sensor, config = search_scene
    matrices = np.broadcast_to(
        Rotation.from_euler("y", 85, degrees=True).as_matrix(), (len(orbit.time_s), 3, 3)
    )
    result = maximum_feasible_slowdown(orbit, matrices, sensor, config, hardware())
    assert result.status == SlowdownSearchStatus.GEOMETRY_FAILURE
    assert result.max_feasible_s is None
    for kwargs in ({"tolerance": 0}, {"max_evaluations": 2}, {"target_margin_fraction": 1}):
        with pytest.raises(ValueError):
            maximum_feasible_slowdown(*search_scene, hardware(), **kwargs)
