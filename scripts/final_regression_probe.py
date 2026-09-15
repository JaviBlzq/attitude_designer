"""Instrumented native acceptance; not a substitute for human usability testing.

Run with QT_QPA_PLATFORM unset. QT_SCALE_FACTOR may be supplied for DPI checks.
Dialogs use deterministic responses so this script never overwrites user files.
"""

from __future__ import annotations

import json
import os
import time
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QToolTip, QWidget

from stk_attitude_designer.adcs.config import AnalysisFidelity
from stk_attitude_designer.adcs.inertia import InertiaMode
from stk_attitude_designer.domain.maneuvers import HoldManeuver, RepeatMode, ScanManeuver
from stk_attitude_designer.domain.project import ProgramMode, Project, ProjectConfig
from stk_attitude_designer.ui.export_dialog import PreExportDialog
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "final_regression_evidence" / ("dpi_" + os.getenv("QT_SCALE_FACTOR", "1"))


def wait_current(app, window):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        app.processEvents()
        if window.solution_state == SolutionState.CURRENT:
            QTest.qWait(120)
            return
        QTest.qWait(25)
    raise RuntimeError(f"Calculation did not finish: {window.result_state_banner.text()}")


def run():
    if os.getenv("QT_QPA_PLATFORM") == "offscreen":
        raise RuntimeError("This probe requires native Qt, not offscreen")
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    observations = {"platform": app.platformName(), "sizes": [], "workflows": {}, "dialogs": []}

    def message(parent, title, text, *args):
        observations["dialogs"].append({"title": title, "text": text})
        return QMessageBox.StandardButton.Ok

    with (
        patch(
            "stk_attitude_designer.ui.main_window.QSettings",
            lambda *args: QSettings(str(OUT / "probe_settings.ini"), QSettings.Format.IniFormat),
        ),
        patch.object(QMessageBox, "information", message),
        patch.object(QMessageBox, "warning", message),
        patch.object(QMessageBox, "critical", message),
        patch.object(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Discard),
    ):
        w = MainWindow()
        w.showNormal()
        w.resize(1366, 768)
        wait_current(app, w)
        try:
            from stk_attitude_designer.domain.presets import PRESETS

            preset = next(key for key in PRESETS if key.startswith("Realistic Pendulum"))
            w.load_preset(preset)
            wait_current(app, w)
            w.mode_tabs.setCurrentIndex(0)
            dest = OUT / "A_basic.a"
            def verification(project, solution, parent):
                dialog = PreExportDialog(project, solution, parent)
                def capture_and_accept():
                    dialog.grab().save(str(OUT / 'pre_export_dialog.png'))
                    observations['pre_export_dialog_size'] = [dialog.width(), dialog.height()]
                    dialog.accept()
                QTimer.singleShot(250, capture_and_accept)
                return dialog
            with (
                patch.object(QFileDialog, "getSaveFileName", lambda *a: (str(dest), "")),
                patch('stk_attitude_designer.ui.main_window.PreExportDialog', verification),
            ):
                w.export_stk()
            assert dest.exists() and w._is_current_solution()
            observations["workflows"]["A"] = {"export_bytes": dest.stat().st_size, "preset": preset}

            p = Project(
                ProjectConfig(project_name="Final pause regression", duration_s=300),
                maneuvers=[
                    ScanManeuver(
                        "Scan A",
                        duration_s=120,
                        period_s=120,
                        min_angle_deg=-30,
                        max_angle_deg=30,
                        repeat_mode=RepeatMode.DURATION,
                    ),
                    HoldManeuver("Hold", 120, duration_s=20, axes=["Roll"]),
                    ScanManeuver(
                        "Scan B",
                        140,
                        duration_s=160,
                        period_s=120,
                        min_angle_deg=-30,
                        max_angle_deg=30,
                        repeat_mode=RepeatMode.DURATION,
                    ),
                ],
                program_mode=ProgramMode.SEQUENTIAL,
            )
            w.project = p
            w._project_replaced()
            w.load_into_ui()
            w.schedule_regeneration()
            wait_current(app, w)
            s = w.solution
            hold = (s.time_s >= 120) & (s.time_s < 140)
            # SO(3) finite differences straddle boundaries. Test exact commanded
            # derivatives throughout Hold and physical derivatives away from the stencil.
            interior = (s.time_s > 120.3) & (s.time_s < 139.7)
            assert not s.has_errors
            assert np.ptp(s.roll_deg[hold]) < 1e-10
            assert np.max(np.abs(s.ypr_rate_deg_s[hold])) < 1e-10
            assert np.max(np.abs(s.ypr_accel_deg_s2[hold])) < 1e-10
            assert np.max(np.abs(s.body_rate_deg_s[interior])) < 1e-10
            assert np.max(np.abs(s.body_accel_deg_s2[interior])) < 1e-10
            assert s.roll_deg[np.searchsorted(s.time_s, 141)] > -30
            w._time_changed(130)
            observations["workflows"]["B"] = {
                "hold_span_deg": float(np.ptp(s.roll_deg[hold])),
                "hold_peak_rate": float(np.max(np.abs(s.body_rate_deg_s[hold]))),
                "hold_peak_accel": float(np.max(np.abs(s.body_accel_deg_s2[hold]))),
                "warnings": s.warnings,
                "resolved_segments": len(s.resolved_segments),
            }

            for width, height in [(1366, 768), (1920, 1080), (1100, 700)]:
                for mode in [0, 1]:
                    w.showNormal()
                    w.resize(width, height)
                    w.mode_tabs.setCurrentIndex(mode)
                    app.processEvents()
                    QTest.qWait(250)
                    name = f"{width}x{height}_mode{mode}.png"
                    assert w.grab().save(str(OUT / name))
                    observations["sizes"].append(
                        {
                            "requested": [width, height],
                            "actual": [w.width(), w.height()],
                            "dpr": w.devicePixelRatioF(),
                            "mode": mode,
                            "screenshot": name,
                            "plots": [w.plots.width(), w.plots.height()],
                            "viewer": [w.viewer.width(), w.viewer.height()],
                            "timeline": [w.timeline_widget.width(), w.timeline_widget.height()],
                        }
                    )

            w.mode_tabs.setCurrentIndex(1)
            w.adcs_panel.inertia.mass_spin.setValue(175)
            w.adcs_panel.inertia.bus_x.setValue(1.2)
            w.adcs_panel.inertia.mode_combo.setCurrentIndex(
                w.adcs_panel.inertia.mode_combo.findData(InertiaMode.GEOMETRY)
            )
            w.adcs_panel.wheels.load_pyramid()
            w.adcs_panel.fidelity.setCurrentText(AnalysisFidelity.PRELIMINARY_ADCS.value)
            w.adcs_panel.payload.payload_enabled.setChecked(True)
            wait_current(app, w)
            w.mode_tabs.setCurrentIndex(0)
            assert w.project.adcs.geometry.mass_kg == 175
            assert w.project.adcs.inertia_mode == InertiaMode.GEOMETRY
            observations["workflows"]["C"] = {
                "effective_inertia": w.project.adcs.effective_inertia().matrix().tolist(),
                "summary": w.project_summary.lbl_spacecraft.text(),
            }

            item = w.adcs_panel.wheels.table.item(0, 4)
            old = item.text()
            item.setText("invalid")
            assert w.solution_state == SolutionState.ERROR and not w.export_button.isEnabled()
            blocked = []
            with patch.object(
                QFileDialog, "getSaveFileName", lambda *a: blocked.append(True) or ("", "")
            ):
                w.export_stk(skip_dialog=True)
                w.export_csv()
                w.export_adcs_csv()
                w.export_adcs_summary()
                w.export_engineering_summary()
            assert not blocked
            item.setText(old)
            wait_current(app, w)
            observations["workflows"]["D"] = {
                "invalid_exports_opened_chooser": len(blocked),
                "recovered": w.solution_state.value,
            }
            for value in range(291, 301):
                w.mission.duration.setValue(value)
                app.processEvents()
            wait_current(app, w)
            assert w.solution.time_s[-1] == 300
            assert w._solution_revision == w._project_revision
            observations["workflows"]["E"] = {
                "last_time": float(w.solution.time_s[-1]),
                "revision": w._solution_revision,
            }

            saved = OUT / "F_complex.attproj.json"
            with patch.object(QFileDialog, "getSaveFileName", lambda *a: (str(saved), "")):
                assert w.save_as()
            before = deepcopy(w.project.to_dict())
            w.new_project()
            w._load_path(saved)
            wait_current(app, w)
            assert w.project.to_dict() == before
            observations["workflows"]["F"] = {
                "roundtrip_equal": True,
                "path": saved.name,
                "note": "New/Open callbacks in same process; separate-process reopening not exercised here.",
            }

            w.adcs_panel.wheels.table.item(0, 9).setCheckState(Qt.CheckState.Unchecked)
            wait_current(app, w)
            assert w.adcs_solution.summary_metrics["allocation_rank"] == 3
            three_rank = w.adcs_solution.summary_metrics["allocation_rank"]
            w.adcs_panel.wheels.table.item(1, 9).setCheckState(Qt.CheckState.Unchecked)
            wait_current(app, w)
            assert not w._is_current_solution()
            observations["workflows"]["G"] = {
                "one_disabled_rank": three_rank,
                "two_disabled_rank": w.adcs_solution.summary_metrics["allocation_rank"],
                "rank_two_export_blocked": not w._is_current_solution(),
            }
            w.adcs_panel.wheels.load_pyramid()
            wait_current(app, w)

            for name, callback in [
                ("attitude.csv", w.export_csv),
                ("adcs.csv", w.export_adcs_csv),
                ("summary.json", w.export_adcs_summary),
                ("engineering.md", w.export_engineering_summary),
            ]:
                target = OUT / name
                with patch.object(
                    QFileDialog, "getSaveFileName", lambda *a, t=target: (str(t), "")
                ):
                    callback()
                assert target.exists(), f"Export failed: {name}"

            help_rows = {}
            for widget in w.findChildren(QWidget):
                field_id = widget.property("field_id")
                if field_id and field_id not in help_rows:
                    help_rows[field_id] = {
                        "tooltip": widget.toolTip(),
                        "accessible_description": widget.accessibleDescription(),
                        "visible": widget.isVisible(),
                    }
            observations["installed_help"] = help_rows
            w.mission.name.setFocus()
            QTest.keyClick(w.mission.name, Qt.Key.Key_Tab)
            observations["keyboard_tab_moves_focus"] = app.focusWidget() is not w.mission.name
            w.showNormal()
            w.resize(1366, 768)
            w.mode_tabs.setCurrentIndex(0)
            app.processEvents()
            w.grab().save(str(OUT / "final_basic.png"))
            target = next(widget for widget in w.findChildren(QWidget)
                          if widget.property('field_id') == 'SC01' and widget.isVisible())
            QTest.mouseMove(target, target.rect().center())
            QTest.qWait(900)
            observations['native_tooltip_visible'] = QToolTip.isVisible()
            w.grab().save(str(OUT / 'hover_help.png'))
        finally:
            (OUT / "observations.json").write_text(
                json.dumps(observations, indent=2, ensure_ascii=False, default=str),
                encoding="utf-8",
            )
            w.pool.waitForDone(20000)
            w._dirty = False
            w.close()
            app.processEvents()
    print(json.dumps({"evidence": str(OUT), "workflows": list(observations["workflows"])}))


if __name__ == "__main__":
    run()
