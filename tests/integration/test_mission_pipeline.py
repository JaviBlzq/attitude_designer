"""Phase 6 end-to-end tests for the single non-GUI mission entry point."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from stk_attitude_designer.adcs.config import AdcsConfig
from stk_attitude_designer.adcs.feasibility import analyze_fmc_feasibility
from stk_attitude_designer.adcs.inertia import SpacecraftInertia
from stk_attitude_designer.adcs.optimizer import maximum_feasible_slowdown
from stk_attitude_designer.adcs.wheel_config import WheelGeometry
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode, GeometryFeasibility
from stk_attitude_designer.domain.limits import AttitudeLimits, LimitSetting
from stk_attitude_designer.domain.maneuvers import Axis, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.mission import (
    MissionComputationStatus,
    MissionRequestContext,
)
from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
    TLEOrbitDefinition,
)
from stk_attitude_designer.domain.project import (
    MissionGeometryConfig,
    Project,
    ProjectConfig,
)
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.exporters import load_project, save_project
from stk_attitude_designer.geometry.wgs84 import WGS84_A
from stk_attitude_designer.orbit import SGP4Propagator
from stk_attitude_designer.pipeline import solve_mission
from stk_attitude_designer.pointing import FMCLaw

EPOCH = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
VANGUARD_LINE1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
VANGUARD_LINE2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"


def _limits() -> AttitudeLimits:
    limits = AttitudeLimits()
    limits.max_body_rate_deg_s = LimitSetting(True, 20.0)
    limits.max_body_accel_deg_s2 = LimitSetting(True, 20.0)
    limits.max_body_jerk_deg_s3 = LimitSetting(False, 100.0)
    return limits


def mission_project(
    *,
    duration=60.0,
    step=0.1,
    mode=FMCMode.SLOWDOWN,
    slowdown=0.7,
    scan=True,
    torque=0.3,
) -> Project:
    adcs = AdcsConfig(inertia=SpacecraftInertia(4, 5, 3))
    adcs.set_wheel_geometry(WheelGeometry.PYRAMID)
    adcs.payload.enabled = False
    for wheel in adcs.wheels:
        wheel.max_torque_Nm = torque
        wheel.max_momentum_Nms = 10.0
        wheel.max_speed_rpm = 100000.0
    maneuvers = []
    if scan:
        maneuvers.append(
            ScanManeuver(
                "roll",
                axis=Axis.ROLL,
                min_angle_deg=-6,
                max_angle_deg=6,
                duration_s=duration,
                cycles=duration / 10.0,
                profile=ProfileKind.SINUSOIDAL,
                period_s=10.0,
            )
        )
    end = min(45.0, duration)
    start = min(15.0, max(0.0, end - 6.0))
    transition = min(3.0, (end - start) / 2.0)
    return Project(
        config=ProjectConfig(duration_s=duration, calculation_dt_s=step),
        limits=_limits(),
        maneuvers=maneuvers,
        adcs=adcs,
        orbit=OrbitDefinition(
            OrbitType.KEPLERIAN,
            EPOCH,
            keplerian=KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0),
        ),
        sensor=SensorDefinition(),
        fmc=FMCConfig(
            mode=mode,
            slowdown_factor=slowdown,
            start_time_s=start,
            end_time_s=end,
            transition_time_s=transition,
            max_off_nadir_deg=40,
        ),
        mission_geometry=MissionGeometryConfig(True),
    )


@pytest.fixture(scope="module")
def large_roll_solution():
    return solve_mission(mission_project())


def test_one_entry_point_produces_complete_roll_fmc_mission(large_roll_solution):
    result = large_roll_solution
    assert result.computation_status == MissionComputationStatus.COMPLETE
    assert result.geometry_status == result.adcs_status == result.fmc_status
    assert result.fmc_status == GeometryFeasibility.PASS
    assert len(result.time_s) == 601
    assert result.orbit is result.mission_geometry.orbit
    assert result.fmc.final_geometry is result.mission_geometry
    assert result.fmc_feasibility.adcs is result.adcs
    for timeline in (
        result.programmed_attitude.time_s,
        result.orbit.time_s,
        result.final_attitude.time_s,
        result.adcs.time_s,
    ):
        np.testing.assert_array_equal(timeline, result.time_s)
    assert result.orbit.r_ecef_m.shape == (601, 3)
    assert result.final_attitude.quaternion_xyzw.shape == (601, 4)
    assert result.adcs.wheel_torque_Nm.shape == (601, 4)
    euler = Rotation.from_matrix(result.final_attitude.body_to_vvlh.copy()).as_euler(
        "zyx", degrees=True
    )
    assert np.max(np.abs(euler[:, 2])) == pytest.approx(6.0, abs=0.05)
    assert result.summary_metrics["achieved_along_speed_m_s"] == pytest.approx(2113, abs=35)
    assert result.summary_metrics["s_max"] is None


def test_scenario_2a_and_2b_actuator_trade_changes_only_feasibility(large_roll_solution):
    small = solve_mission(mission_project(torque=0.05))
    large = large_roll_solution
    assert small.geometry_status == large.geometry_status == GeometryFeasibility.PASS
    assert small.adcs_status == small.fmc_status == GeometryFeasibility.FAIL
    assert large.adcs_status == large.fmc_status == GeometryFeasibility.PASS
    np.testing.assert_array_equal(
        small.mission_geometry.footprint_center_ecef_m,
        large.mission_geometry.footprint_center_ecef_m,
    )
    assert small.summary_metrics["worst_rw_torque_usage"] == pytest.approx(
        1.67803, abs=1e-5
    )
    assert large.summary_metrics["worst_rw_torque_usage"] == pytest.approx(
        0.279671, abs=1e-6
    )


def test_ground_lock_complete_solution_preserves_phase4_residual():
    project = mission_project(duration=40, mode=FMCMode.GROUND_LOCK, scan=False, torque=1.0)
    result = solve_mission(project)
    assert result.computation_status == MissionComputationStatus.COMPLETE
    assert result.fmc_status == GeometryFeasibility.PASS
    assert result.summary_metrics["achieved_ground_speed_m_s"] < 0.01
    assert result.summary_metrics["residual_ground_speed_m_s"] < 4.2e-9
    with_roll = solve_mission(
        mission_project(duration=40, mode=FMCMode.GROUND_LOCK, scan=True, torque=1.0)
    )
    assert with_roll.geometry_status == with_roll.fmc_status == GeometryFeasibility.WARNING
    assert any(
        event.code == "GROUND_LOCK_SUPPRESSES_FOOTPRINT_SCAN"
        and event.severity.value == "WARNING"
        for event in with_roll.events
    )


def test_rank_loss_is_structured_adcs_failure():
    project = mission_project(duration=20, mode=FMCMode.OFF, scan=False)
    project.adcs.wheels[0].enabled = False
    project.adcs.wheels[1].enabled = False
    result = solve_mission(project)
    assert result.computation_status == MissionComputationStatus.COMPLETE
    assert result.geometry_status == GeometryFeasibility.PASS
    assert result.adcs_status == result.fmc_status == GeometryFeasibility.FAIL
    assert result.fmc_feasibility.limiting_constraint["name"] == "CONTROLLABILITY_LOSS"


def test_invalid_footprint_uses_mask_nan_and_structured_geometry_failure():
    project = mission_project(duration=20, mode=FMCMode.OFF, scan=False)
    project.sensor = SensorDefinition(mount_pitch_deg=85)
    result = solve_mission(project)
    assert result.computation_status == MissionComputationStatus.COMPLETE
    assert result.geometry_status == result.fmc_status == GeometryFeasibility.FAIL
    invalid = ~result.mission_geometry.valid_center
    assert np.any(invalid)
    assert np.all(np.isnan(result.mission_geometry.footprint_center_ecef_m[invalid]))
    assert not np.any(result.mission_geometry.footprint_center_ecef_m[invalid] == 0)


def test_sgp4_and_fmc_off_use_the_same_pipeline():
    tle = TLEOrbitDefinition(VANGUARD_LINE1, VANGUARD_LINE2, "Vanguard 1")
    epoch = SGP4Propagator(tle).metadata.epoch_utc
    project = mission_project(duration=2, step=0.5, mode=FMCMode.OFF, scan=False)
    project.orbit = OrbitDefinition(OrbitType.TLE, epoch, tle=tle)
    result = solve_mission(project)
    assert result.computation_status == MissionComputationStatus.COMPLETE
    assert result.orbit.r_teme_m.shape == (5, 3)
    assert result.fmc.config.mode == FMCMode.OFF


def test_save_load_reproduces_pipeline_and_revision_digest(tmp_path):
    project = mission_project(duration=10, step=0.5, mode=FMCMode.OFF, scan=False)
    before = solve_mission(project)
    loaded = load_project(save_project(tmp_path / "mission", project))
    after = solve_mission(loaded)
    assert before.revision_id == after.revision_id
    assert before.configuration_digest == after.configuration_digest
    np.testing.assert_array_equal(before.orbit.r_ecef_m, after.orbit.r_ecef_m)
    np.testing.assert_array_equal(
        before.mission_geometry.footprint_center_ecef_m,
        after.mission_geometry.footprint_center_ecef_m,
    )
    np.testing.assert_array_equal(before.adcs.wheel_torque_Nm, after.adcs.wheel_torque_Nm)


def test_context_identifiers_support_stale_result_rejection():
    context = MissionRequestContext(revision_id="revision-12", solve_request_id="request-7")
    result = solve_mission(Project(), context)
    assert result.computation_status == MissionComputationStatus.DISABLED
    assert result.belongs_to("revision-12", "request-7")
    assert not result.belongs_to("revision-13", "request-7")
    assert not result.belongs_to("revision-12", "request-8")


def test_disabled_mission_is_bitwise_legacy_and_does_not_inject_fmc_boundaries():
    project = mission_project(duration=10, step=0.7, scan=True)
    project.mission_geometry = MissionGeometryConfig(False)
    project.fmc = FMCConfig(
        mode=FMCMode.SLOWDOWN,
        slowdown_factor=0.7,
        start_time_s=2.05,
        end_time_s=7.95,
        transition_time_s=1.5,
    )
    legacy = generate_solution(project)
    result = solve_mission(project)
    assert result.computation_status == MissionComputationStatus.DISABLED
    assert result.orbit is result.final_attitude is result.adcs is None
    for name in (
        "time_s",
        "quaternion_stk",
        "body_rate_deg_s",
        "body_accel_deg_s2",
    ):
        np.testing.assert_array_equal(
            getattr(result.programmed_attitude, name), getattr(legacy, name)
        )
    assert not any(
        np.any(result.time_s == boundary) for boundary in (2.05, 3.55, 6.45, 7.95)
    )


def test_non_grid_fmc_boundaries_are_injected_once_into_canonical_timebase():
    project = mission_project(duration=10, step=0.7, mode=FMCMode.SLOWDOWN, scan=False)
    project.fmc = FMCConfig(
        mode=FMCMode.SLOWDOWN,
        slowdown_factor=0.3,
        start_time_s=2.0,
        end_time_s=8.0,
        transition_time_s=1.5,
        max_off_nadir_deg=40,
    )
    result = solve_mission(project)
    for boundary in (2.0, 3.5, 6.5, 8.0):
        assert np.count_nonzero(result.time_s == boundary) == 1
    np.testing.assert_array_equal(result.time_s, result.orbit.time_s)
    np.testing.assert_array_equal(result.time_s, result.adcs.time_s)


def test_malformed_tle_becomes_partial_structured_error():
    project = mission_project(duration=2, step=0.5, mode=FMCMode.OFF, scan=False)
    project.orbit = OrbitDefinition(
        OrbitType.TLE,
        EPOCH,
        tle=TLEOrbitDefinition("bad", "bad", "Malformed"),
    )
    result = solve_mission(project)
    assert result.computation_status == MissionComputationStatus.PARTIAL_ERROR
    assert result.programmed_attitude is not None
    assert result.orbit is None
    assert result.errors
    assert any(event.code == "ORBIT_SOLVE_FAILED" for event in result.events)


def test_smax_trade_study_reuses_unified_mission_components_and_regression():
    project = mission_project(duration=60, step=0.5, scan=False)
    mission = solve_mission(project)
    reference = analyze_fmc_feasibility(
        FMCLaw(
            project.sensor,
            mission.fmc.nominal_geometry.body_to_vvlh,
            replace(project.fmc, slowdown_factor=0.55),
        ).solve(mission.orbit),
        project.adcs,
    )
    peak = reference.adcs.summary_metrics["peak_wheel_torque_Nm"]
    for wheel in project.adcs.wheels:
        wheel.max_torque_Nm = peak / 0.85
    search = maximum_feasible_slowdown(
        mission.orbit,
        mission.fmc.nominal_geometry.body_to_vvlh,
        project.sensor,
        project.fmc,
        project.adcs,
        assume_monotonic=True,
        tolerance=0.01,
    )
    assert search.max_feasible_s == pytest.approx(0.546875, abs=1e-12)
    assert search.evaluations == 12
    assert search.boundary.worst_torque_usage == pytest.approx(0.84517, abs=1e-4)
