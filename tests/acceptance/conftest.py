"""Deterministic mission fixtures for the v4 acceptance scenarios."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone

import pytest

from stk_attitude_designer.adcs.config import AdcsConfig
from stk_attitude_designer.adcs.inertia import SpacecraftInertia
from stk_attitude_designer.adcs.wheel_config import WheelGeometry
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.limits import AttitudeLimits, LimitSetting
from stk_attitude_designer.domain.maneuvers import Axis, HoldManeuver, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
)
from stk_attitude_designer.domain.project import (
    MissionGeometryConfig,
    Project,
    ProjectConfig,
)
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.geometry.wgs84 import WGS84_A
from stk_attitude_designer.pipeline import solve_mission


def acceptance_project(
    *, mode: FMCMode, scan: bool, duration_s: float = 60.0
) -> Project:
    limits = AttitudeLimits()
    limits.max_body_rate_deg_s = LimitSetting(True, 20.0)
    limits.max_body_accel_deg_s2 = LimitSetting(True, 20.0)
    limits.max_body_jerk_deg_s3 = LimitSetting(False, 100.0)
    adcs = AdcsConfig(inertia=SpacecraftInertia(4.0, 5.0, 3.0))
    adcs.set_wheel_geometry(WheelGeometry.PYRAMID)
    adcs.payload.enabled = False
    for wheel in adcs.wheels:
        wheel.max_torque_Nm = 0.050
        wheel.max_momentum_Nms = 1.0
        wheel.max_speed_rpm = 6000.0
    maneuvers = [HoldManeuver("Nadir hold", duration_s=duration_s)]
    if scan:
        maneuvers = [
            ScanManeuver(
                "Roll scan",
                axis=Axis.ROLL,
                min_angle_deg=-6.0,
                max_angle_deg=6.0,
                duration_s=duration_s,
                cycles=duration_s / 10.0,
                profile=ProfileKind.SINUSOIDAL,
                period_s=10.0,
            )
        ]
    if mode == FMCMode.GROUND_LOCK:
        fmc = FMCConfig(
            mode=mode,
            slowdown_factor=1.0,
            start_time_s=10.0,
            end_time_s=30.0,
            transition_time_s=2.5,
            max_off_nadir_deg=40.0,
        )
        sensor = SensorDefinition(fov_cross_track_deg=5.0, fov_along_track_deg=5.0)
    else:
        fmc = FMCConfig(
            mode=mode,
            slowdown_factor=0.70,
            start_time_s=15.0,
            end_time_s=45.0,
            transition_time_s=3.0,
            max_off_nadir_deg=40.0,
        )
        sensor = SensorDefinition()
    return Project(
        config=ProjectConfig(duration_s=duration_s, calculation_dt_s=0.1),
        limits=limits,
        maneuvers=maneuvers,
        adcs=adcs,
        orbit=OrbitDefinition(
            OrbitType.KEPLERIAN,
            datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
            keplerian=KeplerianOrbitDefinition(
                WGS84_A + 561000.0, 0.0, 97.60, 120.0, 0.0, 0.0
            ),
        ),
        sensor=sensor,
        fmc=fmc,
        mission_geometry=MissionGeometryConfig(True),
    )


@pytest.fixture(scope="session")
def nominal_case():
    project = acceptance_project(mode=FMCMode.OFF, scan=False)
    return project, solve_mission(project)


@pytest.fixture(scope="session")
def slowdown_case():
    project = acceptance_project(mode=FMCMode.SLOWDOWN, scan=True)
    return project, solve_mission(project)


@pytest.fixture(scope="session")
def programmed_scan_case(slowdown_case):
    project, _ = slowdown_case
    programmed_project = replace(project, fmc=replace(project.fmc, mode=FMCMode.OFF))
    return programmed_project, solve_mission(programmed_project)


@pytest.fixture(scope="session")
def ground_lock_case():
    project = acceptance_project(mode=FMCMode.GROUND_LOCK, scan=False, duration_s=40.0)
    return project, solve_mission(project)
