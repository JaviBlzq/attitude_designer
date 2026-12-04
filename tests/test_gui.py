import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox

from stk_attitude_designer.adcs.config import AnalysisFidelity
from stk_attitude_designer.domain.maneuvers import HoldManeuver
from stk_attitude_designer.exporters import save_project
from stk_attitude_designer.stk import read_attitude_file
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState


@pytest.mark.gui
def test_main_window_launch_edit_and_add(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    assert window.windowTitle().startswith("STK Attitude Designer")
    old = window.project.config.duration_s
    window.mission.duration.setValue(old + 1)
    assert window.project.config.duration_s == old + 1
    count = len(window.project.maneuvers)
    window.maneuver_list._append(HoldManeuver("Added"))
    assert len(window.project.maneuvers) == count + 1
    window.maneuver_list.list.setCurrentRow(count)
    assert window.editor.maneuver.name == "Added"


@pytest.mark.gui
def test_window_project_load_and_export_action(qtbot, tmp_path, monkeypatch):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution is not None, timeout=5000)
    project_path = save_project(tmp_path / "saved", window.project)
    window.project.config.project_name = "changed"
    window._load_path(project_path)
    assert window.project.config.project_name == "Untitled"
    assert window.solution_state == SolutionState.NO_SOLUTION
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=5000)
    output = tmp_path / "gui-export.a"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (str(output), ""))
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: QMessageBox.StandardButton.Ok
    )
    window.export_stk()
    headers, data = read_attitude_file(output)
    assert len(data) == int(headers["NumberOfAttitudePoints"])


@pytest.mark.gui
def test_window_preset_loading(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    # Test Realistic S-Curve Pendulum (smooth turnaround, zero discontinuities)
    window.load_preset("Realistic Pendulum (Roll ±30° S-Curve, Entire Sim)")
    assert len(window.project.maneuvers) == 1
    scan = window.project.maneuvers[0]
    assert scan.min_angle_deg == -30.0
    assert scan.max_angle_deg == 30.0

    assert window.solution is None
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution is not None, timeout=5000)
    assert not window.solution.has_errors
    assert "ALL CONSTRAINTS VALID" in window.status_button.text()
    assert window.export_button.isEnabled()


@pytest.mark.gui
def test_pre_export_dialog_checks(qtbot):
    from stk_attitude_designer.domain.presets import create_preset_project
    from stk_attitude_designer.engine.timeline import generate_solution
    from stk_attitude_designer.ui.export_dialog import PreExportDialog

    proj = create_preset_project("Ideal Pendulum (Roll ±30°, 1°/s, Entire Sim)")
    sol = generate_solution(proj)

    dlg = PreExportDialog(proj, sol)
    qtbot.addWidget(dlg)
    dlg.show()
    assert dlg.windowTitle().startswith("STK 13")
    assert dlg.proceed_btn.isEnabled()


@pytest.mark.gui
def test_metrics_panel_update(qtbot):
    from stk_attitude_designer.domain.presets import create_preset_ideal_pendulum
    from stk_attitude_designer.ui.metrics_panel import MetricsPanel

    panel = MetricsPanel()
    qtbot.addWidget(panel)
    scan = create_preset_ideal_pendulum()
    panel.set_maneuver(scan)

    assert "120.00 s" in panel.lbl_m_timing.text()
    assert "60.0°" in panel.lbl_m_range.text()
    assert "1.000 deg/s" in panel.lbl_m_rate.text()


@pytest.mark.gui
def test_preliminary_adcs_workspace_calculates_and_supports_wheel_failure(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.adcs_panel.fidelity.setCurrentText(AnalysisFidelity.PRELIMINARY_ADCS.value)
    assert window.adcs_solution is None
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.adcs_solution is not None, timeout=5000)
    assert window.adcs_solution.summary_metrics["allocation_rank"] == 3
    assert window.analysis_tabs.tabText(1).startswith("ADCS")

    enabled_item = window.adcs_panel.wheels.table.item(0, 9)
    enabled_item.setCheckState(Qt.CheckState.Unchecked)
    assert window.solution_state == SolutionState.STALE
    window.schedule_regeneration()
    qtbot.waitUntil(
        lambda: (
            window.adcs_solution is not None
            and window.adcs_solution.summary_metrics["enabled_wheel_count"] == 3
        ),
        timeout=5000,
    )
    assert window.adcs_solution.summary_metrics["allocation_rank"] == 3


@pytest.mark.gui
def test_tier_orbit_and_power_editor_round_trip(qtbot):
    from stk_attitude_designer.adcs.config import AdcsConfig
    from stk_attitude_designer.domain.orbit import OrbitType
    from stk_attitude_designer.ui.adcs_panel import AdcsPanel
    from stk_attitude_designer.ui.orbit_panel import OrbitPanel

    window = MainWindow()
    qtbot.addWidget(window)
    orbit = OrbitPanel()
    qtbot.addWidget(orbit)
    orbit.load(None)
    orbit.propagator.setCurrentIndex(orbit.propagator.findData("j2_numerical"))
    orbit.apply(window.project)
    assert window.project.orbit.orbit_type == OrbitType.J2_NUMERICAL
    orbit.load(window.project.orbit)
    assert orbit.propagator.currentText() == "J2 Numerical"

    config = AdcsConfig()
    adcs = AdcsPanel()
    qtbot.addWidget(adcs)
    adcs.load(config)
    adcs.disturbance_enabled.setChecked(True)
    adcs.disturbance_mode.setCurrentText("physics")
    adcs.dipole_fields[1].setValue(0.125)
    adcs.closed_fields["initial_mode"].setCurrentText("DETUMBLE")
    adcs.power.enabled.setChecked(True)
    adcs.power.fields["initial_soc"].setValue(73.5)
    adcs.apply(config)
    assert config.disturbance.mode == "physics"
    assert config.disturbance.residual_dipole_Am2 == [0, 0.125, 0]
    assert config.closed_loop.initial_mode == "DETUMBLE"
    assert config.initial_soc == pytest.approx(0.735)


@pytest.mark.gui
def test_tier_plot_channels_follow_result_availability(qtbot):
    from types import SimpleNamespace

    import numpy as np

    from stk_attitude_designer.ui.plot_panel import PlotPanel

    time = np.array([0.0, 1.0, 2.0])
    panel = PlotPanel()
    qtbot.addWidget(panel)
    panel.solution = SimpleNamespace(
        time_s=time,
        events=[],
        power_soc={"soc": [0.85, 0.84, 0.83]},
        environment_series={"shadow_fraction": [0, 1, 0]},
        closed_loop=SimpleNamespace(
            time_s=time,
            mode_history=["DETUMBLE", "DETUMBLE", "FINE_NADIR"],
        ),
    )
    panel.tabs.setTabVisible(7, True)
    panel.tabs.setTabVisible(10, True)
    panel._draw_page(7)
    assert list(panel.axes[7].lines[0].get_ydata()) == [85, 84, 83]
    assert panel.axes[7].collections
    panel._draw_page(10)
    assert [tick.get_text() for tick in panel.axes[10].get_yticklabels()] == [
        "DETUMBLE", "FINE_NADIR",
    ]
    panel.clear_solution()
    assert not panel.tabs.isTabVisible(7)
    assert not panel.tabs.isTabVisible(10)
