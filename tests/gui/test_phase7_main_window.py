"""Unified Phase 7 GUI orchestration and state-machine tests."""

from __future__ import annotations

import os
from datetime import datetime, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
)
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState


def project_with_geometry() -> Project:
    project = Project(config=ProjectConfig(duration_s=8.0, calculation_dt_s=0.5))
    project.mission_geometry = MissionGeometryConfig(True)
    project.orbit = OrbitDefinition(
        OrbitType.KEPLERIAN,
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        keplerian=KeplerianOrbitDefinition(),
    )
    project.sensor = SensorDefinition()
    project.fmc = FMCConfig(
        enabled=True,
        mode=FMCMode.SLOWDOWN,
        slowdown_factor=0.5,
        start_time_s=1.0,
        end_time_s=7.0,
        transition_time_s=1.0,
    )
    return project


def test_main_window_publishes_one_mission_solution_to_all_views(qtbot):
    window = MainWindow(project_with_geometry())
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    mission = window.mission_solution
    assert mission is not None
    assert window.solution is mission.programmed_attitude
    assert window.viewer.mission_solution is mission
    assert window.map_view.solution is mission
    assert window.plots.mission_solution is mission
    assert window.adcs_solution is mission.adcs


def test_shared_cursor_updates_map_viewer_plot_and_timeline_without_solve(qtbot):
    window = MainWindow(project_with_geometry())
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    request_id = window._request_id
    window.playback.set_time(4.0)
    assert window.map_view.current_index > 0
    assert window.viewer.current_time_s == 4.0
    assert window.plots.current_time == 4.0
    assert window.timeline_widget.current_time_s == 4.0
    window.map_view.global_view()
    window.viewer.set_camera_preset("earth_overview")
    assert window._request_id == request_id


def test_mission_edit_marks_stale_and_republishes_current_revision(qtbot):
    window = MainWindow(project_with_geometry())
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    previous = window.mission_solution
    window.orbit_panel.semi_major_axis.setValue(window.orbit_panel.semi_major_axis.value() + 1.0)
    assert window.solution_state == SolutionState.STALE
    assert not window.export_button.isEnabled()
    assert window.mission_solution is previous
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    assert window.mission_solution is not previous
    assert window.mission_solution.belongs_to(
        str(window._project_revision), str(window._request_id)
    )


def test_mode_switch_and_camera_operations_are_non_physical(qtbot):
    window = MainWindow(project_with_geometry())
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    request_id = window._request_id
    window.mode_tabs.setCurrentIndex(1)
    window.mode_tabs.setCurrentIndex(0)
    window.map_view.fit_orbit()
    window.map_view.fit_footprint()
    window.viewer.set_layer_visible("Orbit", False)
    assert window._request_id == request_id
