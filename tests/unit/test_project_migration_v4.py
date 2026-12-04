"""Phase 6 project schema, migration, and v4 physical configuration persistence."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pytest

from stk_attitude_designer.adcs.wheel_config import WheelGeometry
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
    TLEOrbitDefinition,
)
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project
from stk_attitude_designer.domain.project_migration import migrate_project_dict
from stk_attitude_designer.domain.sensor import SensorDefinition, SensorGeometryType

EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc)
TLE1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
TLE2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"


def configured_project() -> Project:
    project = Project(mission_geometry=MissionGeometryConfig(True))
    project.orbit = OrbitDefinition(
        OrbitType.KEPLERIAN,
        EPOCH,
        keplerian=KeplerianOrbitDefinition(
            semi_major_axis_m=7_100_000,
            eccentricity=0.01,
            inclination_deg=98.1,
            raan_deg=21,
            arg_perigee_deg=37,
            mean_anomaly_deg=42,
        ),
    )
    project.sensor = SensorDefinition(
        name="Mounted EO",
        sensor_type=SensorGeometryType.CONICAL,
        cone_half_angle_deg=3.2,
        mount_roll_deg=1.2,
        mount_pitch_deg=-2.3,
        mount_yaw_deg=3.4,
        mount_offset_m=(0.1, -0.2, 0.3),
    )
    project.fmc = FMCConfig(
        mode=FMCMode.GROUND_LOCK,
        slowdown_factor=0.63,
        start_time_s=5,
        end_time_s=25,
        transition_time_s=2,
        max_off_nadir_deg=41,
    )
    project.adcs.set_wheel_geometry(WheelGeometry.PYRAMID)
    project.adcs.set_pyramid_cant_angle(61.25)
    project.adcs.wheels[0].enabled = False
    project.adcs.wheels[1].initial_speed_rpm = -432.1
    project.adcs.wheels[2].max_torque_Nm = 0.123
    return project


def test_v4_roundtrip_preserves_orbit_sensor_fmc_and_pyramid_metadata():
    project = configured_project()
    restored = Project.from_dict(project.to_dict())
    assert restored.to_dict() == project.to_dict()
    assert restored.mission_geometry.enabled
    assert restored.orbit.orbit_type == OrbitType.KEPLERIAN
    assert restored.sensor.mount_offset_m == (0.1, -0.2, 0.3)
    assert restored.fmc.mode == FMCMode.GROUND_LOCK
    assert restored.adcs.wheel_geometry == WheelGeometry.PYRAMID
    assert restored.adcs.pyramid_cant_angle_deg == 61.25
    assert not restored.adcs.wheels[0].enabled
    assert restored.adcs.wheels[1].initial_speed_rpm == -432.1
    assert restored.adcs.wheels[2].max_torque_Nm == 0.123
    for wheel in restored.adcs.wheels:
        angle = np.rad2deg(np.arccos(np.clip(wheel.unit_axis[2], -1, 1)))
        assert angle == pytest.approx(61.25, abs=1e-12)


def test_tle_and_each_fmc_mode_roundtrip():
    for mode in (FMCMode.OFF, FMCMode.SLOWDOWN, FMCMode.GROUND_LOCK):
        project = configured_project()
        project.orbit = OrbitDefinition(
            OrbitType.TLE,
            EPOCH,
            tle=TLEOrbitDefinition(TLE1, TLE2, "Vanguard"),
        )
        project.fmc = FMCConfig(
            enabled=mode != FMCMode.OFF,
            mode=mode,
            slowdown_factor=0.37,
            start_time_s=5,
            end_time_s=25,
            transition_time_s=2,
        )
        assert Project.from_dict(project.to_dict()).to_dict() == project.to_dict()


@pytest.mark.parametrize(
    "geometry",
    [
        WheelGeometry.ORTHOGONAL,
        WheelGeometry.PYRAMID,
        WheelGeometry.TETRAHEDRAL,
        WheelGeometry.CUSTOM,
    ],
)
def test_every_wheel_preset_and_custom_axes_roundtrip(geometry):
    project = Project()
    if geometry == WheelGeometry.CUSTOM:
        axes = [[1, 2, 3], [-2, 1, 0.5], [0.2, -1, 2], [1, 0, -1], [0, 1, -1]]
        project.adcs.set_wheel_geometry(geometry, axes=axes)
    else:
        project.adcs.set_wheel_geometry(geometry)
    project.adcs.wheels[-1].enabled = False
    project.adcs.wheels[0].initial_speed_rpm = 321.5
    expected_axes = np.array([wheel.unit_axis for wheel in project.adcs.wheels])
    restored = Project.from_dict(project.to_dict())
    assert restored.adcs.wheel_geometry == geometry
    np.testing.assert_allclose(
        [wheel.unit_axis for wheel in restored.adcs.wheels], expected_axes, atol=0, rtol=0
    )
    assert not restored.adcs.wheels[-1].enabled
    assert restored.adcs.wheels[0].initial_speed_rpm == 321.5


@pytest.mark.parametrize("legacy_version", [1, 2, 3])
def test_legacy_migration_is_deterministic_and_does_not_enable_synthetic_mission(
    legacy_version,
):
    legacy = Project().to_dict()
    legacy["version"] = legacy_version
    legacy.pop("schema_version")
    legacy.pop("mission_geometry")
    legacy.pop("orbit", None)
    legacy.pop("sensor", None)
    legacy.pop("fmc", None)
    first, source = migrate_project_dict(legacy)
    second, _ = migrate_project_dict(legacy)
    assert source == legacy_version
    assert first == second
    assert first["version"] == 4 and first["schema_version"] == "4.0.0"
    assert first["mission_geometry"] == {"enabled": False}
    assert not any(key in first for key in ("orbit", "sensor", "fmc"))
    restored = Project.from_dict(legacy)
    assert not restored.mission_geometry.enabled
    assert restored.orbit is restored.sensor is restored.fmc is None


def test_enabled_and_disabled_mission_flag_roundtrip_exactly():
    for enabled in (False, True):
        project = Project(mission_geometry=MissionGeometryConfig(enabled))
        restored = Project.from_dict(project.to_dict())
        assert restored.mission_geometry.enabled is enabled
