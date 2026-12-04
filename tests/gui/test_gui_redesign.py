"""Workflow-shell acceptance tests for the v4 GUI redesign."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.orbit_panel import OrbitPanel
from stk_attitude_designer.ui.solution_state import SolutionState
from stk_attitude_designer.viewer import MissionViewer3D

TLE1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
TLE2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"


@pytest.mark.gui
def test_every_primary_workflow_page_is_reachable(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    expected = {
        "mission",
        "orbit",
        "spacecraft",
        "attitude",
        "reaction_wheels",
        "sensor",
        "timeline",
        "fmc",
        "overview",
        "plots",
        "ground_map",
        "mission_3d",
        "adcs",
        "export",
    }
    assert set(window.navigation.page_keys) == expected
    for key in expected:
        window.mode_tabs.setCurrentIndex(1)
        window.navigation.set_current_page(key)
        assert window.navigation.currentItem().data(0, 256) == key
        assert window.workspace_stack.currentWidget() is not None


@pytest.mark.gui
def test_tle_controls_are_explicit_and_parsed_metadata_is_visible(qtbot):
    panel = OrbitPanel()
    qtbot.addWidget(panel)
    panel.tle_radio.setChecked(True)
    assert panel.tle_form.isVisibleTo(panel)
    panel.tle_line1.setText(TLE1)
    panel.tle_line2.setText(TLE2)
    panel.validate_tle_button.click()
    assert panel.tle_status.text() == "Valid TLE"
    assert panel.tle_metadata["norad"].text() == "00005"
    assert panel.tle_metadata["inclination"].text().endswith("°")
    assert panel.tle_metadata["mean_motion"].text().endswith("rev/day")
    panel.keplerian_radio.setChecked(True)
    assert panel.keplerian_form.isVisibleTo(panel)
    assert not panel.tle_form.isVisibleTo(panel)


@pytest.mark.gui
@pytest.mark.parametrize("width,height", [(1366, 768), (1600, 900), (1920, 1080)])
def test_workflow_layout_resizes_without_zero_sized_visualizations(qtbot, width, height):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(width, height)
    window.show()
    qtbot.wait(20)
    for key in ("plots", "ground_map", "mission_3d"):
        window.navigation.set_current_page(key)
        qtbot.wait(10)
        current = window.workspace_stack.currentWidget()
        assert current.width() > 300
        assert current.height() > 250
    assert window.centralWidget().minimumSizeHint().width() <= width


@pytest.mark.gui
def test_basic_advanced_switch_uses_the_same_project_editors(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.sensor_panel.cross_fov.setValue(3.25)
    window.mode_tabs.setCurrentIndex(1)
    assert window.sensor_panel.cross_fov.value() == pytest.approx(3.25)
    assert window.sensor_panel.yaw.isVisibleTo(window.sensor_panel)
    window.mode_tabs.setCurrentIndex(0)
    assert window.sensor_panel.cross_fov.value() == pytest.approx(3.25)
    assert not window.sensor_panel.yaw.isVisibleTo(window.sensor_panel)


@pytest.mark.gui
def test_map_and_3d_views_have_explanatory_empty_states(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.debounce.stop()
    window.map_view.set_solution(None)
    assert window.map_view.empty_state.isVisibleTo(window.map_view)
    assert "No mission solution" in window.map_view.empty_state.text()

    viewer = MissionViewer3D()
    qtbot.addWidget(viewer)
    assert viewer.render_error
    assert "3D Mission View unavailable" in viewer.diagnostic_panel.text()


@pytest.mark.gui
def test_view_navigation_and_cursor_do_not_recalculate(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    request_id = window._request_id
    for key in ("overview", "plots", "ground_map", "mission_3d"):
        window.navigation.set_current_page(key)
    window.map_view.global_view()
    window.viewer.set_camera_preset("earth_overview")
    window.playback.set_time(1.0)
    assert window._request_id == request_id
