"""Phase 8 STK export coverage for programmed and final mission attitudes."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pytest

from stk_attitude_designer.adcs.config import AdcsConfig
from stk_attitude_designer.adcs.inertia import SpacecraftInertia
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.maneuvers import HoldManeuver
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
from stk_attitude_designer.stk import (
    read_attitude_file,
    write_attitude_file,
    write_mission_attitude_file,
)
from stk_attitude_designer.ui.export_dialog import PreExportDialog


def _project(mode: FMCMode = FMCMode.SLOWDOWN) -> Project:
    adcs = AdcsConfig(inertia=SpacecraftInertia(4.0, 5.0, 3.0))
    for wheel in adcs.wheels:
        wheel.max_torque_Nm = 1.0
        wheel.max_momentum_Nms = 10.0
        wheel.max_speed_rpm = 100000.0
    return Project(
        config=ProjectConfig(duration_s=20.0, calculation_dt_s=0.2),
        maneuvers=[HoldManeuver("Nadir hold", duration_s=20.0)],
        adcs=adcs,
        orbit=OrbitDefinition(
            OrbitType.KEPLERIAN,
            datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
            keplerian=KeplerianOrbitDefinition(
                WGS84_A + 561000.0, 0.0, 97.6, 120.0, 0.0, 0.0
            ),
        ),
        sensor=SensorDefinition(),
        fmc=FMCConfig(
            mode=mode,
            slowdown_factor=0.7,
            start_time_s=5.0,
            end_time_s=15.0,
            transition_time_s=2.0,
            max_off_nadir_deg=40.0,
        ),
        mission_geometry=MissionGeometryConfig(True),
    )


def test_export_programmed_attitude_unchanged(tmp_path):
    mission = solve_mission(_project())
    legacy_path = write_attitude_file(
        tmp_path / "legacy.a", _project().config, mission.programmed_attitude
    ).path
    repeat_path = write_attitude_file(
        tmp_path / "repeat.a", _project().config, mission.programmed_attitude
    ).path
    assert legacy_path.read_bytes() == repeat_path.read_bytes()


def test_export_final_attitude_fmc_slowdown(tmp_path):
    project = _project()
    mission = solve_mission(project)
    final_report = write_mission_attitude_file(tmp_path / "final.a", project.config, mission)
    _, final_data = read_attitude_file(final_report.path)
    _, programmed_data = read_attitude_file(
        write_attitude_file(
            tmp_path / "programmed.a", project.config, mission.programmed_attitude
        ).path
    )
    settled = (final_data[:, 0] >= 7.0) & (final_data[:, 0] <= 13.0)
    assert np.max(np.abs(final_data[settled, 2])) > 1e-3
    assert not np.allclose(final_data[:, 1:], programmed_data[:, 1:])


def test_export_final_fmc_off_uses_reference_to_body_convention(tmp_path):
    project = _project(FMCMode.OFF)
    mission = solve_mission(project)
    _, final_data = read_attitude_file(
        write_mission_attitude_file(tmp_path / "final-off.a", project.config, mission).path
    )
    _, programmed_data = read_attitude_file(
        write_attitude_file(
            tmp_path / "programmed-off.a", project.config, mission.programmed_attitude
        ).path
    )
    np.testing.assert_allclose(final_data, programmed_data, atol=2e-15, rtol=0)


def test_export_final_attitude_ground_lock(tmp_path):
    project = _project(FMCMode.GROUND_LOCK)
    mission = solve_mission(project)
    _, data = read_attitude_file(
        write_mission_attitude_file(tmp_path / "ground-lock.a", project.config, mission).path
    )
    assert np.ptp(data[:, 2]) > 1e-3


def test_export_final_quaternion_normalization(tmp_path):
    project = _project()
    mission = solve_mission(project)
    report = write_mission_attitude_file(tmp_path / "norm.a", project.config, mission)
    _, data = read_attitude_file(report.path)
    assert np.max(np.abs(np.linalg.norm(data[:, 1:], axis=1) - 1.0)) < 1e-6


def test_export_final_monotonic_timestamps(tmp_path):
    project = _project()
    mission = solve_mission(project)
    report = write_mission_attitude_file(tmp_path / "time.a", project.config, mission)
    _, data = read_attitude_file(report.path)
    assert np.all(np.diff(data[:, 0]) > 0)


def test_export_final_unavailable_when_geometry_disabled(tmp_path):
    mission = solve_mission(Project())
    with pytest.raises(ValueError, match="final attitude is unavailable"):
        write_mission_attitude_file(tmp_path / "missing.a", Project().config, mission)


@pytest.mark.gui
def test_export_dialog_radio_buttons(qtbot):
    project = _project()
    mission = solve_mission(project)
    dialog = PreExportDialog(
        project,
        mission.programmed_attitude,
        mission_solution=mission,
    )
    qtbot.addWidget(dialog)
    assert dialog.programmed_radio.isChecked()
    assert dialog.final_radio.isEnabled()
    dialog.final_radio.setChecked(True)
    assert dialog.export_final_attitude
    assert dialog.double_fmc_warning.isVisibleTo(dialog)
    assert "PASS" in dialog.selected_validation_label.text()

    disabled = solve_mission(Project())
    disabled_dialog = PreExportDialog(Project(), disabled.programmed_attitude)
    qtbot.addWidget(disabled_dialog)
    assert not disabled_dialog.final_radio.isEnabled()
