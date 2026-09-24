"""Wheel geometry edits propagate through the existing recalculation workflow."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import Qt

from stk_attitude_designer.adcs.config import AnalysisFidelity
from stk_attitude_designer.adcs.wheel_config import WheelGeometry
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState
from stk_attitude_designer.ui.wheel_panel import WheelPanel


@pytest.mark.gui
def test_wheel_presets_cant_and_failures_recalculate_main_window(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.adcs_panel.fidelity.setCurrentText(AnalysisFidelity.PRELIMINARY_ADCS.value)
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.adcs_solution is not None, timeout=10000)
    panel = window.adcs_panel.wheels
    panel.load_pyramid()
    assert window.project.adcs.wheel_geometry == WheelGeometry.PYRAMID
    assert window.solution_state == SolutionState.STALE
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: window.solution_state == SolutionState.CURRENT, timeout=10000)
    before = window.adcs_solution
    panel.cant_angle.setValue(30)
    assert window.solution_state == SolutionState.STALE
    window.schedule_regeneration()
    qtbot.waitUntil(
        lambda: window.adcs_solution is not before
        and window.project.adcs.pyramid_cant_angle_deg == 30,
        timeout=10000,
    )
    np.testing.assert_allclose(
        [w.unit_axis[2] for w in window.project.adcs.wheels], np.cos(np.pi / 6)
    )
    assert "Pure body torque authority" in panel.authority_label.text()
    panel.table.item(0, 9).setCheckState(Qt.CheckState.Unchecked)
    window.schedule_regeneration()
    qtbot.waitUntil(
        lambda: window.adcs_solution.summary_metrics["enabled_wheel_count"] == 3, timeout=10000
    )
    panel.table.item(1, 9).setCheckState(Qt.CheckState.Unchecked)
    window.schedule_regeneration()
    qtbot.waitUntil(lambda: not window.adcs_solution.summary_metrics["controllable"], timeout=10000)


@pytest.mark.gui
def test_tetrahedral_and_arbitrary_custom_wheel_edits(qtbot):
    panel = WheelPanel()
    qtbot.addWidget(panel)
    panel.load_tetrahedral()
    assert panel.geometry == WheelGeometry.TETRAHEDRAL
    assert panel.configuration_metrics["rank"] == 3
    panel.select_custom()
    panel.add_wheel()
    panel.add_wheel()
    assert len(panel.value()) == 6 and panel.geometry == WheelGeometry.CUSTOM
    panel.table.item(0, 1).setText("2")
    np.testing.assert_allclose(np.linalg.norm(panel.value()[0].unit_axis), 1)
