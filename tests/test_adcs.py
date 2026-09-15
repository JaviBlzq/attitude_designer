from __future__ import annotations

from copy import deepcopy
from dataclasses import fields

import numpy as np
import pytest

from stk_attitude_designer.adcs.allocation import (
    allocate_wheel_torque,
    prepare_wheel_allocation,
)
from stk_attitude_designer.adcs.analysis import analyze_adcs
from stk_attitude_designer.adcs.config import (
    AdcsConfig,
    PayloadConfig,
    PowerProxyConfig,
    SettlingConfig,
    SettlingMode,
)
from stk_attitude_designer.adcs.disturbance import DisturbanceConfig, disturbance_torque
from stk_attitude_designer.adcs.inertia import SpacecraftInertia, validate_inertia_matrix
from stk_attitude_designer.adcs.monte_carlo import (
    DistributionSpec,
    DistributionType,
    MonteCarloConfig,
    _copy_for_run,
    _perturb,
    run_monte_carlo,
)
from stk_attitude_designer.adcs.optimization import OptimizationObjective, optimize_project
from stk_attitude_designer.adcs.payload import (
    analyze_payload,
    off_nadir_timeline,
    settling_timeline,
)
from stk_attitude_designer.adcs.power import power_proxy
from stk_attitude_designer.adcs.rigid_body import required_body_torque
from stk_attitude_designer.adcs.solution import AdcsSolution
from stk_attitude_designer.adcs.wheel import ReactionWheel
from stk_attitude_designer.adcs.wheel_config import orthogonal_three_wheels, pyramid_four_wheels
from stk_attitude_designer.adcs.wheel_dynamics import integrate_wheel_states
from stk_attitude_designer.domain.maneuvers import ProfileKind, SlewManeuver, TimingMode
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.domain.solution import (
    AttitudeSolution,
    EngineeringEvent,
    EventType,
)


def attitude(
    time=(0.0, 1.0, 2.0, 3.0),
    rate=None,
    accel=None,
    roll=None,
    events=(),
) -> AttitudeSolution:
    t = np.asarray(time, dtype=float)
    n = len(t)
    zeros = np.zeros((n, 3))
    q = np.zeros((n, 4))
    q[:, 3] = 1
    return AttitudeSolution(
        t,
        np.zeros(n) if roll is None else np.asarray(roll, float),
        np.zeros(n),
        np.zeros(n),
        q,
        zeros.copy(),
        zeros.copy(),
        zeros.copy() if rate is None else np.asarray(rate, float),
        zeros.copy() if accel is None else np.asarray(accel, float),
        zeros.copy(),
        tuple(events),
    )


def test_diagonal_and_full_inertia_are_positive_definite():
    assert np.allclose(SpacecraftInertia(10, 11, 12).matrix(), np.diag([10, 11, 12]))
    SpacecraftInertia(10, 11, 12, 0.2, -0.1, 0.3).matrix()


@pytest.mark.parametrize(
    "matrix,message",
    [
        (np.array([[1, 1, 0], [0, 1, 0], [0, 0, 1]]), "symmetric"),
        (np.diag([1, 0, 2]), "positive definite"),
    ],
)
def test_invalid_inertia_rejected(matrix, message):
    with pytest.raises(ValueError, match=message):
        validate_inertia_matrix(matrix)


def test_rigid_body_zero_and_pure_roll_cases():
    zero = np.zeros((2, 3))
    assert np.allclose(required_body_torque(np.diag([10, 20, 30]), zero, zero), 0)
    accel = np.array([[np.rad2deg(0.1), 0, 0]])
    torque = required_body_torque(np.diag([10, 20, 30]), np.zeros((1, 3)), accel)
    assert np.allclose(torque, [[1, 0, 0]])


def test_rigid_body_gyroscopic_cross_term():
    rate = np.rad2deg(np.array([[1.0, 1.0, 0.0]]))
    torque = required_body_torque(np.diag([2.0, 3.0, 4.0]), rate, np.zeros((1, 3)))
    assert np.allclose(torque, [[0, 0, 1]])


def test_orthogonal_allocation_sign_convention():
    requested = np.array([[0.1, 0.2, 0.3]])
    wheel_torque, diagnostics = allocate_wheel_torque(requested, orthogonal_three_wheels())
    assert np.allclose(wheel_torque, -requested)
    assert diagnostics.rank == 3
    assert diagnostics.redundancy == 0


def test_pyramid_pseudoinverse_reconstructs_spacecraft_torque():
    wheels = pyramid_four_wheels()
    requested = np.array([[0.02, -0.03, 0.01], [-0.01, 0.0, 0.04]])
    wheel_torque, diagnostics = allocate_wheel_torque(requested, wheels)
    matrix = np.column_stack([wheel.unit_axis for wheel in wheels])
    assert np.allclose(-wheel_torque @ matrix.T, requested)
    assert diagnostics.redundancy == 1


def test_disabled_wheel_reallocates_and_rank_deficiency_rejected():
    wheels = pyramid_four_wheels()
    wheels[0].enabled = False
    torque, diagnostics = allocate_wheel_torque(np.array([[0.01, 0.02, 0.03]]), wheels)
    assert torque[0, 0] == 0
    assert diagnostics.rank == 3
    for wheel in wheels[2:]:
        wheel.enabled = False
    with pytest.raises(ValueError, match="three enabled"):
        allocate_wheel_torque(np.zeros((1, 3)), wheels, strict=True)
    _torque_unc, diag_unc = allocate_wheel_torque(np.zeros((1, 3)), wheels)
    assert not diag_unc.controllable
    assert diag_unc.rank < 3


def test_weighted_allocation_moves_load_from_expensive_wheel():
    wheels = pyramid_four_wheels()
    unweighted, _ = allocate_wheel_torque(np.array([[0.02, 0.01, 0.03]]), wheels)
    wheels[0].allocation_weight = 20
    weighted, _ = allocate_wheel_torque(np.array([[0.02, 0.01, 0.03]]), wheels)
    assert abs(weighted[0, 0]) < abs(unweighted[0, 0])


def test_prepared_allocation_reuses_geometry_but_refreshes_limits():
    wheels = pyramid_four_wheels()
    requested = np.array([[0.02, -0.03, 0.01], [-0.01, 0.0, 0.04]])
    prepared = prepare_wheel_allocation(wheels)
    expected, expected_diagnostics = allocate_wheel_torque(requested, wheels)
    actual, actual_diagnostics = allocate_wheel_torque(requested, wheels, prepared=prepared)
    assert np.array_equal(actual, expected)
    assert np.array_equal(
        actual_diagnostics.axis_torque_envelope_Nm,
        expected_diagnostics.axis_torque_envelope_Nm,
    )

    wheels[0].max_torque_Nm *= 2
    _, updated_diagnostics = allocate_wheel_torque(requested, wheels, prepared=prepared)
    assert not np.array_equal(
        updated_diagnostics.axis_torque_envelope_Nm,
        expected_diagnostics.axis_torque_envelope_Nm,
    )

    wheels[0].axis[0] += 0.1
    with pytest.raises(ValueError, match="does not match"):
        allocate_wheel_torque(requested, wheels, prepared=prepared)


def test_wheel_momentum_speed_and_nonuniform_time():
    wheel = ReactionWheel("RW", [1, 0, 0], wheel_inertia_kgm2=0.5)
    time = np.array([0.0, 0.5, 2.0, 100.0])
    momentum, rpm, active, _ = integrate_wheel_states(time, np.full((4, 1), 0.01), [wheel])
    assert momentum[-1, 0] == pytest.approx(1.0)
    assert rpm[-1, 0] == pytest.approx(1 / 0.5 * 60 / (2 * np.pi))
    assert not active.any()


def test_zero_torque_preserves_initial_speed():
    wheel = ReactionWheel("RW", [1, 0, 0], wheel_inertia_kgm2=0.5, initial_speed_rpm=120)
    momentum, rpm, *_ = integrate_wheel_states(np.array([0.0, 2.0]), np.zeros((2, 1)), [wheel])
    assert np.allclose(rpm, 120)
    assert np.allclose(momentum, 0.5 * 120 * 2 * np.pi / 60)


def test_constant_and_sinusoidal_disturbance():
    config = DisturbanceConfig(True, [1, 2, 3], [1, 0, 0], 4, 0)
    result = disturbance_torque(np.array([0.0, 1.0]), config)
    assert np.allclose(result[0], [1, 2, 3])
    assert np.allclose(result[1], [2, 2, 3])


def test_fixed_settling_interval_and_threshold_window():
    event = EngineeringEvent(EventType.MANEUVER_END, 1.0, "end")
    sol = attitude(time=(0, 1, 2, 3, 4), events=(event,))
    assert settling_timeline(sol, SettlingConfig(fixed_time_s=2)).tolist() == [
        True,
        False,
        False,
        True,
        True,
    ]
    rates = np.array([[1, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]])
    sol = attitude(rate=rates)
    cfg = SettlingConfig(
        SettlingMode.THRESHOLD,
        rate_threshold_deg_s=0.1,
        accel_threshold_deg_s2=0.1,
        stable_window_s=1.0,
    )
    assert settling_timeline(sol, cfg).tolist() == [False, False, True, True]


def test_payload_off_nadir_rate_and_exposure_constraints():
    sol = attitude(time=(0, 1, 2, 3, 4), roll=(0, 0, 0, 40, 0))
    payload = PayloadConfig(max_off_nadir_deg=30, exposure_time_s=2, minimum_stable_duration_s=0)
    result = analyze_payload(sol, SettlingConfig(), payload, np.zeros(5), "+Z")
    assert result.usable.tolist() == [True, True, True, False, True]
    assert result.exposure_start_valid.tolist() == [True, False, False, False, False]


def test_power_base_wheel_payload_and_energy():
    wheel = ReactionWheel(
        "RW", [1, 0, 0], idle_power_W=2, speed_power_W_per_rpm=0.1, torque_power_W_per_Nm=10
    )
    total, energy = power_proxy(
        np.array([0.0, 3600.0]),
        np.full((2, 1), 100.0),
        np.full((2, 1), 0.2),
        [wheel],
        np.array([True, True]),
        np.array([False, True]),
        PowerProxyConfig(
            base_spacecraft_power_W=100, payload_standby_power_W=20, payload_imaging_power_W=80
        ),
    )
    assert np.allclose(total, [134, 194])
    assert energy == pytest.approx(164)


def test_disturbance_hold_builds_linear_wheel_momentum_and_reports_saturation_time():
    sol = attitude(time=(0, 10, 20, 30))
    config = AdcsConfig(inertia=SpacecraftInertia(1, 1, 1), wheels=orthogonal_three_wheels())
    config.disturbance = DisturbanceConfig(True, [0, 0.001, 0])
    result = analyze_adcs(sol, config)
    assert np.allclose(result.body_torque_required_Nm, 0)
    assert np.allclose(result.wheel_momentum_Nms[:, 1], [0, -0.01, -0.02, -0.03])
    assert result.summary_metrics["estimated_saturation_time_s"] == pytest.approx(4000)


def test_initial_speed_over_limit_creates_speed_saturation():
    wheels = orthogonal_three_wheels()
    wheels[0].initial_speed_rpm = wheels[0].max_speed_rpm * 1.1
    result = analyze_adcs(attitude(), AdcsConfig(wheels=wheels))
    assert any(event.type.value == "WheelSpeedSaturation" for event in result.events)


def test_project_v3_round_trip_includes_custom_adcs():
    project = Project()
    project.adcs.inertia.ixx_kgm2 = 42
    project.adcs.wheels[0].initial_speed_rpm = 123
    loaded = Project.from_dict(project.to_dict())
    assert loaded.to_dict() == project.to_dict()


def test_v2_project_migrates_to_kinematics_only_v3():
    serialized = Project().to_dict()
    serialized["version"] = 2
    serialized.pop("adcs")
    loaded = Project.from_dict(serialized)
    assert loaded.adcs.fidelity.value == "Kinematics Only"
    assert loaded.to_dict()["version"] == 4


def test_monte_carlo_seed_reproducibility_and_run_count():
    config = MonteCarloConfig(10, 77, {"Ixx": DistributionSpec(DistributionType.NORMAL, 0.1)})
    first = run_monte_carlo(attitude(), AdcsConfig(), config)
    second = run_monte_carlo(attitude(), AdcsConfig(), config)
    assert len(first.classifications) == 10
    assert np.array_equal(
        first.metrics["peak_body_torque_Nm"], second.metrics["peak_body_torque_Nm"]
    )
    assert first.pass_fraction + first.warning_fraction + first.failure_fraction == 1


def test_monte_carlo_fast_run_setup_is_exactly_equivalent_to_deepcopy_path():
    base = AdcsConfig()
    base.disturbance.enabled = True
    base.disturbance.constant_Nm = [0.001, -0.002, 0.003]
    specs = {
        "Ixx": DistributionSpec(DistributionType.NORMAL, 0.1),
        "Iyy": DistributionSpec(DistributionType.UNIFORM, 0.05),
        "initial_wheel_speed": DistributionSpec(DistributionType.NORMAL, 0.1),
        "wheel_torque_capability": DistributionSpec(DistributionType.UNIFORM, 0.1),
        "wheel_inertia": DistributionSpec(DistributionType.NORMAL, 0.03),
        "disturbance_torque": DistributionSpec(DistributionType.NORMAL, 0.1),
        "settling_threshold": DistributionSpec(DistributionType.UNIFORM, 0.05),
        "pointing_error_terms": DistributionSpec(DistributionType.NORMAL, 0.02),
    }
    reference_config = deepcopy(base)
    optimized_config = _copy_for_run(base)
    _perturb(reference_config, np.random.default_rng(9217), specs)
    _perturb(optimized_config, np.random.default_rng(9217), specs)
    assert optimized_config.to_dict() == reference_config.to_dict()
    assert base.disturbance.constant_Nm == [0.001, -0.002, 0.003]

    trajectory = attitude(
        rate=[[0, 0, 0], [0.1, -0.2, 0.3], [0.2, -0.1, 0.1], [0, 0, 0]],
        accel=[[0.1, 0, 0], [0, -0.1, 0], [-0.1, 0.1, 0], [0, 0, 0]],
        roll=[0, 2, 3, 1],
    )
    reference = analyze_adcs(trajectory, reference_config)
    optimized = analyze_adcs(
        trajectory,
        optimized_config,
        prepared_allocation=prepare_wheel_allocation(base.wheels),
        prepared_off_nadir_deg=off_nadir_timeline(trajectory),
    )
    for item in fields(AdcsSolution):
        reference_value = getattr(reference, item.name)
        optimized_value = getattr(optimized, item.name)
        if isinstance(reference_value, np.ndarray):
            np.testing.assert_array_equal(optimized_value, reference_value)
        else:
            assert optimized_value == reference_value


def test_minimum_slew_time_optimization_returns_feasible_result():
    maneuver = SlewManeuver(
        "slew",
        target_roll_deg=3,
        axes=["Roll"],
        profile=ProfileKind.S_CURVE,
        timing_mode=TimingMode.DURATION,
        duration_s=10,
        max_rate_deg_s=5,
        max_accel_deg_s2=5,
        max_jerk_deg_s3=5,
    )
    project = Project(ProjectConfig(duration_s=20, calculation_dt_s=0.2), maneuvers=[maneuver])
    project.adcs.inertia = SpacecraftInertia(1, 1, 1)
    for wheel in project.adcs.wheels:
        wheel.max_torque_Nm = 10
        wheel.max_momentum_Nms = 100
        wheel.max_speed_rpm = 1e8
    result = optimize_project(project, OptimizationObjective.MINIMIZE_SLEW_TIME)
    assert result.feasible
    assert result.optimized_value <= result.before_value
    assert result.limiting_constraint


def test_deterministic_pipeline_handles_fifty_thousand_samples_quickly():
    # Functional size regression; no fragile wall-clock assertion.
    sol = attitude(time=np.linspace(0, 100, 50_001))
    result = analyze_adcs(sol, AdcsConfig())
    assert result.wheel_torque_Nm.shape == (50_001, 4)
