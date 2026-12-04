"""Regression coverage for the explicit mission recalculation contract."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import stk_attitude_designer.ui.main_window as main_window_module
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState

TLE1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
TLE2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"


def _count_solves(monkeypatch):
    calls = []
    original = main_window_module.solve_mission

    def counted(*args, **kwargs):
        calls.append(args[0])
        return original(*args, **kwargs)

    monkeypatch.setattr(main_window_module, "solve_mission", counted)
    return calls


def test_physical_edits_wait_for_explicit_calculate(qtbot, monkeypatch):
    calls = _count_solves(monkeypatch)
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    assert window.solution_state == SolutionState.NO_SOLUTION
    assert window.calculate_action.text() == "Calculate"
    assert not window.orbit_panel.isEnabled()
    window.mission_geometry_enabled.setChecked(True)
    assert window.orbit_panel.isEnabled()
    assert window.sensor_panel.isEnabled()
    assert window.fmc_panel.isEnabled()
    window.orbit_panel.tle_line1.setText(TLE1)
    window.orbit_panel.tle_line2.setText(TLE2)
    window.orbit_panel.tle_radio.setChecked(True)
    window.sensor_panel.cross_fov.setValue(window.sensor_panel.cross_fov.value() + 0.1)

    # This is intentionally longer than the retired 180 ms debounce interval.
    qtbot.wait(300)
    assert calls == []
    assert window.solution_state == SolutionState.NO_SOLUTION
    assert "press Calculate" in window.result_state_banner.text()

    window.calculate_action.trigger()
    assert window.solution_state == SolutionState.CALCULATING
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    assert len(calls) == 1
    assert window.analysis_calculate_action.text() == "Recalculate"


def test_sensor_edit_marks_current_result_stale_without_solving(qtbot, monkeypatch):
    calls = _count_solves(monkeypatch)
    window = MainWindow()
    qtbot.addWidget(window)
    window.mission_geometry_enabled.setChecked(True)
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    previous = window.mission_solution

    window.sensor_panel.along_fov.setValue(window.sensor_panel.along_fov.value() + 0.1)
    qtbot.wait(300)
    assert len(calls) == 1
    assert window.solution_state == SolutionState.STALE
    assert window.mission_solution is previous
    assert window.status_button.text() == "STALE — mission inputs changed"
    assert window.calculate_action.text() == "Recalculate"

    window.analysis_calculate_action.trigger()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    assert len(calls) == 2
    assert window.mission_solution is not previous


def test_tle_edit_marks_current_result_stale_without_solving(qtbot, monkeypatch):
    calls = _count_solves(monkeypatch)
    window = MainWindow()
    qtbot.addWidget(window)
    window.mission_geometry_enabled.setChecked(True)
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)

    window.orbit_panel.tle_line1.setText(TLE1)
    window.orbit_panel.tle_line2.setText(TLE2)
    window.orbit_panel.tle_radio.setChecked(True)
    qtbot.wait(300)

    assert len(calls) == 1
    assert window.solution_state == SolutionState.STALE
    assert window.project.orbit.tle.line1 == TLE1
    assert window.project.orbit.tle.line2 == TLE2


def test_view_actions_never_solve_and_normal_calculate_never_runs_smax(
    qtbot, monkeypatch
):
    calls = _count_solves(monkeypatch)

    def unexpected_smax(*_args, **_kwargs):
        raise AssertionError("maximum-slowdown search must be explicitly requested")

    monkeypatch.setattr(main_window_module, "maximum_feasible_slowdown", unexpected_smax)
    window = MainWindow()
    qtbot.addWidget(window)
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    assert len(calls) == 1
    assert window.mission_solution.summary_metrics["s_max"] is None

    for key in ("ground_map", "mission_3d", "plots", "overview"):
        window.navigation.set_current_page(key)
    window.map_view.global_view()
    window.map_view.fit_orbit()
    window.viewer.set_camera_preset("earth_overview")
    window.viewer.set_layer_visible("Orbit", False)
    window.playback.set_time(1.0)
    qtbot.wait(300)
    assert len(calls) == 1


def test_result_for_superseded_revision_is_discarded(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    previous = window.mission_solution
    old_request = window._request_id

    window.mission.duration.setValue(window.mission.duration.value() + 1.0)
    assert window.solution_state == SolutionState.STALE
    window._calculated(old_request, previous, "")

    assert window.solution_state == SolutionState.STALE
    assert window.mission_solution is previous
    assert window._solution_revision != window._project_revision
