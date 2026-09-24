"""Regression tests for the UX/UI implementation audit contract."""

from __future__ import annotations

import os
from copy import deepcopy

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog, QTableWidgetItem, QWidget

from stk_attitude_designer.adcs.inertia import InertiaMode, SpacecraftGeometry
from stk_attitude_designer.domain.maneuvers import (
    Axis,
    CustomManeuver,
    HoldManeuver,
    InitialPosition,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from stk_attitude_designer.domain.project import ProgramMode, Project, ProjectConfig
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.parameter_help import ParameterHelpRegistry
from stk_attitude_designer.ui.solution_state import SolutionState


def _scan(name: str, start: float, duration: float, axis: Axis = Axis.ROLL) -> ScanManeuver:
    return ScanManeuver(
        name,
        start_time_s=start,
        duration_s=duration,
        axis=axis,
        min_angle_deg=-5,
        max_angle_deg=5,
        profile=ProfileKind.SINUSOIDAL,
        period_s=20,
        repeat_mode=RepeatMode.DURATION,
        initial_position=InitialPosition.MINIMUM,
    )


def test_v4_program_round_trip_and_v3_migrates_without_semantic_conversion():
    program = Project(
        ProjectConfig(duration_s=40, calculation_dt_s=0.5),
        maneuvers=[_scan("scan", 0, 20), HoldManeuver("pause", 20, duration_s=5)],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    restored = Project.from_dict(program.to_dict())
    assert restored.to_dict() == program.to_dict()
    assert restored.program_mode == ProgramMode.SEQUENTIAL

    old = deepcopy(program.to_dict())
    old["version"] = 3
    old.pop("program_mode")
    legacy = Project.from_dict(old)
    assert legacy.program_mode == ProgramMode.LEGACY_ABSOLUTE


def test_sequential_scan_hold_scan_pauses_and_resumes_continuously():
    project = Project(
        ProjectConfig(duration_s=50, calculation_dt_s=0.25),
        maneuvers=[
            _scan("scan A", 0, 20),
            HoldManeuver("stable", 20, duration_s=10, axes=["Roll"]),
            _scan("scan B", 30, 20),
        ],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    solution = generate_solution(project)
    hold = (solution.time_s >= 20) & (solution.time_s <= 30)
    np.testing.assert_allclose(solution.roll_deg[hold], -5.0, atol=1e-10)
    assert not solution.has_errors
    assert solution.roll_deg[np.searchsorted(solution.time_s, 30)] == pytest.approx(-5.0)
    # The resumed pattern advances after the boundary; it did not run behind the Hold.
    assert solution.roll_deg[np.searchsorted(solution.time_s, 31)] > -5.0


def test_sequential_pause_at_nonzero_rate_is_blocked_instead_of_jumping():
    project = Project(
        ProjectConfig(duration_s=20, calculation_dt_s=0.1),
        maneuvers=[
            _scan("active scan", 0, 10),
            HoldManeuver("bad pause", 5, duration_s=2, axes=["Roll"]),
        ],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    solution = generate_solution(project)
    assert solution.has_errors
    messages = [event.message for event in solution.constraint_violations]
    assert any("Hold starts while Roll rate" in message for message in messages)
    assert any("Same-axis overlap" in message for message in messages)


def test_different_axes_can_overlap_but_same_axis_cannot():
    valid = Project(
        ProjectConfig(duration_s=20, calculation_dt_s=0.2),
        maneuvers=[_scan("roll", 0, 20), _scan("pitch", 0, 20, Axis.PITCH)],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    assert not generate_solution(valid).has_errors

    invalid = deepcopy(valid)
    invalid.maneuvers[1].axis = Axis.ROLL
    assert generate_solution(invalid).has_errors


def test_roll_scan_can_run_with_pitch_hold_then_pitch_slew():
    project = Project(
        ProjectConfig(duration_s=30, calculation_dt_s=0.1),
        maneuvers=[
            _scan("roll scan", 0, 30),
            HoldManeuver("pitch hold", 0, duration_s=5, axes=["Pitch"]),
            SlewManeuver(
                "pitch slew",
                5,
                duration_s=5,
                axes=["Pitch"],
                target_pitch_deg=8,
                profile=ProfileKind.QUINTIC,
                timing_mode=TimingMode.DURATION,
            ),
        ],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    solution = generate_solution(project)
    assert not solution.has_errors
    assert np.max(np.abs(solution.roll_deg)) > 4
    assert solution.pitch_deg[np.searchsorted(solution.time_s, 10)] == pytest.approx(8)


def test_program_ending_before_scenario_preserves_last_commanded_state():
    project = Project(
        ProjectConfig(duration_s=20, calculation_dt_s=0.1),
        maneuvers=[
            SlewManeuver(
                "short slew",
                0,
                duration_s=5,
                axes=["Roll"],
                target_roll_deg=12,
                profile=ProfileKind.QUINTIC,
                timing_mode=TimingMode.DURATION,
            )
        ],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    solution = generate_solution(project)
    np.testing.assert_allclose(solution.roll_deg[solution.time_s >= 5], 12, atol=1e-10)


def test_scan_hold_slew_and_partial_final_segment():
    project = Project(
        ProjectConfig(duration_s=35, calculation_dt_s=0.2),
        maneuvers=[
            _scan("scan", 0, 20),
            HoldManeuver("hold", 20, duration_s=5, axes=["Roll"]),
            SlewManeuver(
                "slew",
                start_time_s=25,
                target_roll_deg=10,
                axes=["Roll"],
                profile=ProfileKind.QUINTIC,
                duration_s=20,
            ),
        ],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    solution = generate_solution(project)
    assert solution.time_s[-1] == 35
    assert np.isfinite(solution.roll_deg).all()
    assert solution.roll_deg[-1] < 10  # scenario clips the final slew without inventing completion


@pytest.mark.gui
def test_basic_advanced_share_one_model_and_switch_is_non_physical(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=5000)
    project_id = id(window.project)
    request_id = window._request_id
    thickness = window.project.adcs.geometry.solar_array_thickness_m

    window.mode_tabs.setCurrentIndex(1)
    assert id(window.project) == project_id
    assert window.analysis_tabs.isTabVisible(1)
    assert window.project.adcs.geometry.solar_array_thickness_m == thickness
    assert window._request_id == request_id

    window.adcs_panel.inertia.sa_thickness.setValue(thickness + 0.01)
    assert window.solution_state == SolutionState.STALE
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=5000)
    physical_request = window._request_id

    window.mode_tabs.setCurrentIndex(0)
    assert not window.analysis_tabs.isTabVisible(1)
    assert id(window.project) == project_id
    assert window.project.adcs.geometry.solar_array_thickness_m == pytest.approx(
        thickness + 0.01
    )
    assert window._request_id == physical_request
    window.mode_tabs.setCurrentIndex(1)
    assert window.adcs_panel.inertia.sa_thickness.value() == pytest.approx(thickness + 0.01)
    assert window._request_id == physical_request


@pytest.mark.gui
def test_invalid_input_marks_results_stale_and_blocks_every_export(qtbot, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=5000)
    chooser_calls = []
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (chooser_calls.append(True) or ("ignored", "")),
    )

    window.adcs_panel.wheels.table.setItem(0, 4, QTableWidgetItem("invalid"))
    assert window.solution_state == SolutionState.ERROR
    assert not window.export_button.isEnabled()
    assert not window.export_action.isEnabled()
    assert not window.export_csv_action.isEnabled()
    window.export_stk(skip_dialog=True)
    window.export_csv()
    assert not chooser_calls


@pytest.mark.gui
def test_outdated_worker_result_cannot_replace_newer_edit(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=5000)
    previous_solution = window.solution
    old_request = window._request_id
    window.mission.duration.setValue(window.project.config.duration_s + 1)
    assert window._request_id > old_request
    assert window.solution_state == SolutionState.STALE
    window._calculated(old_request, (previous_solution, window.adcs_solution), "")
    assert window.solution_state == SolutionState.STALE
    assert window._solution_revision != window._project_revision


@pytest.mark.gui
def test_geometry_round_trip_through_modes_and_manual_inertia_is_preserved(qtbot):
    geometry = SpacecraftGeometry(
        mass_kg=321,
        bus_x_m=1.2,
        bus_y_m=1.3,
        bus_z_m=1.4,
        solar_array_thickness_m=0.077,
        payload_boresight_axis="-X",
    )
    project = Project(program_mode=ProgramMode.SEQUENTIAL)
    project.adcs.geometry = geometry
    project.adcs.spacecraft_mass_kg = geometry.mass_kg
    project.adcs.inertia_mode = InertiaMode.MANUAL
    manual_before = deepcopy(project.adcs.inertia)
    window = MainWindow(project)
    qtbot.addWidget(window)
    window.show()

    window.mode_tabs.setCurrentIndex(1)
    window.mode_tabs.setCurrentIndex(0)
    window.mission.duration.setValue(121)
    assert window.project.adcs.geometry.solar_array_thickness_m == pytest.approx(0.077)
    assert window.project.adcs.geometry.payload_boresight_axis == "-X"
    assert window.project.adcs.inertia == manual_before
    assert window.viewer.geometry.solar_array_thickness_m == pytest.approx(0.077)


@pytest.mark.gui
def test_representative_parameter_help_is_central_and_installed(qtbot):
    window = MainWindow(
        Project(
            ProjectConfig(duration_s=20),
            maneuvers=[_scan("help scan", 0, 20)],
            program_mode=ProgramMode.SEQUENTIAL,
        )
    )
    qtbot.addWidget(window)
    window.show()
    required = {"PR02", "PR04", "PR06", "SC02", "SC08", "SC11", "IN01", "IN13", "RW05", "RW06"}
    assert required <= set(ParameterHelpRegistry._records)
    installed = {
        widget.property("field_id")
        for widget in window.findChildren(QWidget)
        if widget.property("field_id")
    }
    assert {"PR02", "PR04", "PR06", "SC02", "SC08", "SC11", "IN13"} <= installed
    for field_id in ("PR02", "PR04", "PR06", "SC02", "SC08", "SC11"):
        widget = next(
            widget
            for widget in window.findChildren(QWidget)
            if widget.property("field_id") == field_id
        )
        assert widget.toolTip()
    assert window.adcs_panel.wheels.table.horizontalHeaderItem(4).toolTip()
    assert window.adcs_panel.wheels.table.horizontalHeaderItem(5).toolTip()
    assert window.viewer.spin_scale.property("field_id") == "VI20"
    assert window.plots.velocity_mode.property("field_id") == "VI11"
    assert window.adcs_panel.inertia.fields["ixx_kgm2"].property("field_id") == "IN13"


@pytest.mark.gui
def test_timeline_contains_all_segment_types_and_selects_by_id(qtbot, tmp_path):
    csv_path = tmp_path / "profile.csv"
    csv_path.write_text("time_s,roll_deg\n0,0\n2,0\n", encoding="utf-8")
    project = Project(
        ProjectConfig(duration_s=20, calculation_dt_s=0.5),
        maneuvers=[
            _scan("scan", 0, 5),
            HoldManeuver("hold", 5, duration_s=2, axes=["Roll"]),
            SlewManeuver("slew", 7, duration_s=2, axes=["Pitch"]),
            CustomManeuver(
                "custom", 9, duration_s=2, axes=["Roll"], csv_path=str(csv_path)
            ),
        ],
        program_mode=ProgramMode.SEQUENTIAL,
    )
    window = MainWindow(project)
    qtbot.addWidget(window)
    window.show()
    window.timeline_widget.repaint()
    qtbot.wait(20)
    assert len(window.timeline_widget._hit_rects) >= 4
    selected = project.maneuvers[1]
    window.timeline_widget.segment_selected.emit(selected.id)
    assert window.maneuver_list._current().id == selected.id
