"""Main desktop window and application orchestration."""

from __future__ import annotations

import logging
import os
import traceback
import typing
from copy import deepcopy
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QToolBar,
    QWidget,
)

from ..adcs.monte_carlo import run_monte_carlo
from ..adcs.optimization import optimize_project
from ..adcs.optimizer import maximum_feasible_slowdown
from ..domain.maneuvers import HoldManeuver
from ..domain.mission import MissionRequestContext, MissionSolution
from ..domain.presets import PRESETS, create_preset_project
from ..domain.project import MissionGeometryConfig, ProgramMode, Project
from ..domain.solution import Severity
from ..exporters import (
    load_project,
    save_project,
    write_adcs_csv,
    write_adcs_summary_json,
    write_csv,
    write_engineering_summary,
)
from ..logger import get_log_file_path
from ..pipeline import solve_mission
from ..resources import resource_path
from ..stk import (
    send_attitude_to_stk,
    stk_api_available,
    write_attitude_file,
    write_mission_attitude_file,
)
from ..viewer import PlaybackController
from . import theme
from .export_dialog import PreExportDialog
from .form_edits import merge_form_edits
from .mission_presentation import MissionPresentationModel
from .parameter_help import install_parameter_help
from .solution_state import SolutionState
from .theme import APP_STYLESHEET
from .workflow_shell import apply_responsive_state, build_workflow_ui

logger = logging.getLogger(__name__)


class WorkerSignals(QObject):
    complete = Signal(int, object, str)


class CalculationTask(QRunnable):
    def __init__(self, request_id: int, project: Project, revision_id: int = 0):
        super().__init__()
        self.request_id = request_id
        self.revision_id = revision_id
        self.project = project
        self.signals = WorkerSignals()

    def run(self):
        try:
            solution = solve_mission(
                self.project,
                MissionRequestContext(
                    revision_id=str(self.revision_id), solve_request_id=str(self.request_id)
                ),
            )
            error = ""
        except Exception:  # noqa: BLE001 - worker boundary reports all calculation failures
            solution = None
            error = traceback.format_exc()
        try:
            self.signals.complete.emit(self.request_id, solution, error)
        except RuntimeError:
            # The window may have been closed while a background calculation
            # was finishing; a deleted Qt receiver/source needs no delivery.
            pass


class StudySignals(QObject):
    complete = Signal(str, int, object, str)


class StudyTask(QRunnable):
    def __init__(self, kind: str, request_id: int, function, *args):
        super().__init__()
        self.kind = kind
        self.request_id = request_id
        self.function = function
        self.args = args
        self.signals = StudySignals()

    def run(self):
        try:
            result = self.function(*self.args)
            error = ""
        except Exception:  # noqa: BLE001 - worker boundary reports all study failures
            result = None
            error = traceback.format_exc()
        try:
            self.signals.complete.emit(self.kind, self.request_id, result, error)
        except RuntimeError:
            pass


class MainWindow(QMainWindow):
    def __init__(self, project: typing.Optional[Project] = None):
        super().__init__()
        self.setWindowTitle("STK Attitude Designer")
        self.resize(1520, 920)
        self.setPalette(theme.engineering_palette())
        self.setStyleSheet(APP_STYLESHEET)

        self.project = project or Project(
            maneuvers=[HoldManeuver("Nominal hold", duration_s=120)],
            program_mode=ProgramMode.SEQUENTIAL,
        )
        self.mission_solution: typing.Optional[MissionSolution] = None
        self.solution = None
        self.adcs_solution = None
        self.monte_carlo_result = None
        self.optimization_result = None
        self.project_path: typing.Optional[Path] = None
        self._request_id = 0
        self._project_revision = 0
        self._solution_revision: typing.Optional[int] = None
        self.solution_state = SolutionState.NO_SOLUTION
        self._study_ids = {"monte_carlo": 0, "optimization": 0}
        self._study_revisions: dict[str, typing.Optional[int]] = {
            "monte_carlo": None,
            "optimization": None,
        }
        self._smax_request_id = 0
        self._dirty = False
        self._inputs_valid = True
        self._tasks = []
        self._loading_ui = False
        self.pool = QThreadPool.globalInstance()

        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(180)
        self.debounce.timeout.connect(self.regenerate)

        self.playback = PlaybackController(self)
        self.playback.time_changed.connect(self._time_changed)

        self._build_ui()
        self._build_menus()
        self._build_toolbar()
        self.load_into_ui()
        self._restore_settings()
        self._set_solution_state(
            SolutionState.NO_SOLUTION,
            "NO SOLUTION — configure the mission, then press Calculate.",
        )

    def _build_ui(self):
        build_workflow_ui(self)

    def _build_toolbar(self):
        tb = QToolBar("Main Operations", self)
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(tb)

        tb.addAction("New", self.new_project)
        tb.addAction("Open…", self.open_project)
        tb.addAction("Save", self.save)
        tb.addSeparator()
        self.calculate_action = tb.addAction("Calculate", self.schedule_regeneration)
        self.calculate_action.setShortcut(QKeySequence("F5"))
        tb.addSeparator()
        self.toolbar_export_stk_action = tb.addAction(
            "Export", lambda: self.navigation.set_current_page("export")
        )
        self.toolbar_export_csv_action = self.toolbar_export_stk_action
        spacer = QWidget()
        spacer.setSizePolicy(
            spacer.sizePolicy().horizontalPolicy().Expanding,
            spacer.sizePolicy().verticalPolicy().Preferred,
        )
        tb.addWidget(spacer)
        tb.addWidget(QLabel("Local engineering analysis"))

    def _goto_workflow_step(self, step: int) -> None:
        if step == 1:
            self.left_tabs.setCurrentIndex(0)
            self.analysis_tabs.setCurrentIndex(0)
        elif step == 2:
            self.analysis_tabs.setCurrentIndex(1)
            self.adcs_panel.tabs.setCurrentIndex(0)
        elif step == 3:
            self.analysis_tabs.setCurrentIndex(1)
            self.adcs_panel.tabs.setCurrentIndex(1)
        elif step == 4:
            self.analysis_tabs.setCurrentIndex(1)
            self.adcs_panel.tabs.setCurrentIndex(2)
        elif step == 5:
            self.analysis_tabs.setCurrentIndex(1)
            self.adcs_panel.tabs.setCurrentIndex(3)
        elif step == 6:
            self.left_tabs.setCurrentIndex(1)

    def _toggle_mode(self, advanced: bool) -> None:
        self.mode_tabs.setCurrentIndex(1 if advanced else 0)

    def _basic_fidelity_changed(self, value: str) -> None:
        if self.adcs_panel.fidelity.currentText() == value:
            return
        self.adcs_panel.fidelity.setCurrentText(value)

    def _advanced_fidelity_changed(self, value: str) -> None:
        self.basic_fidelity.blockSignals(True)
        self.basic_fidelity.setCurrentText(value)
        self.basic_fidelity.blockSignals(False)

    def _set_analysis_mode(self, index: int) -> None:
        """Switch information architecture without touching scientific values."""
        advanced = index == 1
        self.project.adcs.advanced_mode = advanced
        self.adcs_panel.advanced.blockSignals(True)
        self.adcs_panel.advanced.setChecked(advanced)
        self.adcs_panel.advanced.blockSignals(False)
        self.adcs_panel.advanced.setVisible(False)
        self.mission.set_advanced_mode(advanced)
        self.sensor_panel.set_advanced_mode(advanced)
        self.fmc_panel.set_advanced_mode(advanced)
        self.navigation.set_page_visible("reaction_wheels", advanced)
        self.navigation.set_page_visible("adcs", advanced)
        self.analysis_tabs.setTabVisible(1, advanced)
        self.editor.set_basic_mode(not advanced)
        self.plots.set_basic_mode(not advanced)
        cols = (10, 11, 12, 13, 14)
        for c in cols:
            self.adcs_panel.wheels.table.setColumnHidden(c, not advanced)
        self.map_view.set_advanced_mode(advanced)

    def _action(self, menu, text, slot, shortcut=None, checkable=False):
        action = QAction(text, self)
        action.setCheckable(checkable)
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        menu.addAction(action)
        return action

    def _build_menus(self):
        file = self.menuBar().addMenu("&File")
        self._action(file, "&New Project", self.new_project, "Ctrl+N")
        self._action(file, "&Open Project…", self.open_project, "Ctrl+O")
        self._action(file, "&Save", self.save, "Ctrl+S")
        self._action(file, "Save &As…", self.save_as, "Ctrl+Shift+S")

        presets_menu = file.addMenu("Mission &Presets")
        for preset_name in PRESETS:
            act = presets_menu.addAction(preset_name)
            act.triggered.connect(lambda checked=False, name=preset_name: self.load_preset(name))

        self._action(file, "Load &Example Mission", self.load_example)
        file.addSeparator()
        self.export_action = self._action(file, "Export &STK .a…", self.export_stk)
        self.export_csv_action = self._action(file, "Export &CSV…", self.export_csv)
        self.export_adcs_csv_action = self._action(file, "Export ADCS CSV…", self.export_adcs_csv)
        self.export_adcs_summary_action = self._action(
            file, "Export ADCS Summary JSON…", self.export_adcs_summary
        )
        self.export_engineering_action = self._action(
            file, "Export Engineering Summary…", self.export_engineering_summary
        )
        self.send_stk_action = self._action(file, "Send to &STK…", self.send_to_stk)
        self.send_stk_action.setEnabled(stk_api_available())
        file.addSeparator()
        self._action(file, "E&xit", self.close)

        view = self.menuBar().addMenu("&View")
        self._action(view, "Basic Mode", lambda: self._toggle_mode(False), "Ctrl+1")
        self._action(view, "Advanced Mode", lambda: self._toggle_mode(True), "Ctrl+2")
        view.addSeparator()
        self._action(view, "Reset Layout", self.reset_layout)
        view.addSeparator()
        self._action(view, "Load 3D Spacecraft Model…", self.load_model)
        self._action(view, "Use Bundled CubeSat Model", self.use_bundled_model)
        self._action(view, "Model Alignment…", self.edit_model_alignment)
        view.addSeparator()
        self._action(view, "Toggle Body Axes", self.viewer.toggle_body_axes)
        self._action(view, "Toggle Reference Axes", self.viewer.toggle_reference_axes)
        self._action(view, "Toggle Boresight", self.viewer.toggle_boresight)
        self._action(view, "Toggle Reaction Wheel Axes", self.viewer.toggle_wheel_axes)
        self._action(view, "Toggle Ground Grid", self.viewer.toggle_grid)

        analysis = self.menuBar().addMenu("&Analysis")
        self.analysis_calculate_action = self._action(
            analysis, "Calculate", self.schedule_regeneration, "Ctrl+R"
        )
        analysis.addSeparator()
        for label, key in (
            ("Overview", "overview"),
            ("Plots", "plots"),
            ("Ground Map", "ground_map"),
            ("Mission 3D", "mission_3d"),
            ("ADCS", "adcs"),
        ):
            self._action(
                analysis,
                label,
                lambda checked=False, page=key: self.navigation.set_current_page(page),
            )

        help_menu = self.menuBar().addMenu("&Help")
        self._action(help_menu, "Attitude &Kinematics Conventions", self.show_conventions)
        self._action(help_menu, "About STK Attitude Designer", self.show_about)
        help_menu.addSeparator()
        self._action(help_menu, "Open &Log File", self.open_log_file)

    def load_preset(self, preset_name: str):
        if not self._confirm_replace_modified_project():
            return
        logger.info("Loading mission preset '%s'", preset_name)
        self.project = create_preset_project(preset_name)
        self.project.program_mode = ProgramMode.SEQUENTIAL
        self.project_path = None
        self._project_replaced()
        self._dirty = False
        self.load_into_ui()
        self._set_solution_state(
            SolutionState.NO_SOLUTION,
            "NO SOLUTION — preset loaded; press Calculate.",
        )
        self.statusBar().showMessage(f"Loaded preset: {preset_name}; calculation required", 4000)

    def load_into_ui(self):
        self._loading_ui = True
        self.setWindowTitle(
            f"STK Attitude Designer — {self.project.config.project_name}"
            + (" *" if self._dirty else "")
        )
        self.mission.load(self.project.config)
        self.limits.load(self.project.limits)
        self.adcs_panel.load(self.project.adcs)
        self.mission_geometry_enabled.setChecked(self.project.mission_geometry.enabled)
        self._update_mission_geometry_controls()
        self.orbit_panel.load(self.project.orbit)
        self.sensor_panel.load(self.project.sensor)
        self.fmc_panel.load(self.project.fmc, self.project.config.duration_s)
        self._advanced_fidelity_changed(self.project.adcs.fidelity.value)
        self.maneuver_list.load(
            self.project.maneuvers,
            sequential=self.project.program_mode == ProgramMode.SEQUENTIAL,
            scenario_duration=self.project.config.duration_s,
        )
        self.playback.configure(self.project.config.duration_s, self.project.config.preview_fps)
        self.viewer.boresight_axis = self.project.config.boresight_axis
        self.viewer.set_model(
            self.project.model_path,
            self.project.model_alignment_ypr_deg,
            self.project.adcs.geometry,
        )
        self.viewer.set_wheel_axes(self.project.adcs.wheels)
        self.timeline_widget.set_project(self.project)
        self.program_mode_label.setText(
            "Sequential Attitude Program"
            if self.project.program_mode == ProgramMode.SEQUENTIAL
            else "Legacy absolute commands · preserved"
        )
        self.mode_tabs.blockSignals(True)
        self.mode_tabs.setCurrentIndex(1 if self.project.adcs.advanced_mode else 0)
        self.mode_tabs.blockSignals(False)
        self._set_analysis_mode(self.mode_tabs.currentIndex())
        self.project_summary.update_project(
            self.project, self.solution, self.adcs_solution, self.mission_solution
        )
        install_parameter_help(self)

        projected = deepcopy(self.project)
        self.mission.apply(projected.config)
        self.limits.apply(projected.limits)
        self.adcs_panel.apply(projected.adcs)
        self._apply_mission_geometry(projected)
        self._form_snapshot = projected.to_dict()
        self._loading_ui = False

    def _ui_changed(self):
        if self._loading_ui:
            return
        self._update_mission_geometry_controls()
        # Invalidate immediately. A worker for the previous revision must never
        # make an edited project current, but edits never start a new solve.
        self._project_revision += 1
        self._inputs_valid = False
        self._dirty = True
        self.setWindowTitle(f"STK Attitude Designer — {self.project.config.project_name} *")
        had_monte_carlo = self.monte_carlo_result is not None
        had_optimization = self.optimization_result is not None
        self.monte_carlo_result = None
        self.optimization_result = None
        self._study_revisions = {"monte_carlo": None, "optimization": None}
        for kind in self._study_ids:
            self._study_ids[kind] += 1
            getattr(self.adcs_panel, kind).set_error("Study invalidated by project edits.")
        if had_monte_carlo:
            self.adcs_panel.monte_carlo.set_error("Result is outdated after project edits.")
        if had_optimization:
            self.adcs_panel.optimization.set_error("Result is outdated after project edits.")
        self._request_id += 1
        self._smax_request_id += 1
        self.fmc_panel.set_s_max(None)
        self.debounce.stop()
        self._set_solution_state(
            SolutionState.STALE if self.solution is not None else SolutionState.NO_SOLUTION,
            (
                "STALE — mission inputs changed; press Recalculate."
                if self.solution is not None
                else "NO SOLUTION — mission inputs changed; press Calculate."
            ),
        )
        try:
            projected = deepcopy(self.project)
            self.mission.apply(projected.config)
            self.limits.apply(projected.limits)
            self.adcs_panel.apply(projected.adcs)
            self._apply_mission_geometry(projected)
            displayed = projected.to_dict()
            candidate = Project.from_dict(
                merge_form_edits(
                    self.project.to_dict(),
                    self._form_snapshot,
                    displayed,
                )
            )
            candidate.config.validate()
            candidate.adcs.geometry.validate()
            candidate.adcs.inertia.matrix()
        except ValueError as exc:
            self._set_solution_state(
                SolutionState.ERROR,
                f"Results out of date — fix inputs to recalculate. {exc}",
            )
            return
        self.project.config = candidate.config
        self.project.limits = candidate.limits
        self.project.adcs = candidate.adcs
        self.project.orbit = candidate.orbit
        self.project.sensor = candidate.sensor
        self.project.fmc = candidate.fmc
        self.project.mission_geometry = candidate.mission_geometry
        self.adcs_panel._config = self.project.adcs
        self._form_snapshot = displayed
        self._inputs_valid = True
        self.setWindowTitle(f"STK Attitude Designer — {self.project.config.project_name} *")
        self.viewer.boresight_axis = self.project.config.boresight_axis
        self.viewer.update_geometry(self.project.adcs.geometry)
        self.viewer.set_wheel_axes(self.project.adcs.wheels)
        self.playback.configure(self.project.config.duration_s, self.project.config.preview_fps)
        self.timeline_widget.set_project(self.project)
        self.maneuver_list.scenario_duration = self.project.config.duration_s
        self.project_summary.update_project(
            self.project, self.solution, self.adcs_solution, self.mission_solution
        )
        self._set_solution_state(
            SolutionState.STALE if self.solution is not None else SolutionState.NO_SOLUTION,
            (
                "STALE — mission inputs changed; press Recalculate."
                if self.solution is not None
                else "NO SOLUTION — mission inputs changed; press Calculate."
            ),
        )

    def _apply_mission_geometry(self, project: Project) -> None:
        project.mission_geometry = MissionGeometryConfig(self.mission_geometry_enabled.isChecked())
        self.orbit_panel.apply(project)
        self.sensor_panel.apply(project)
        self.fmc_panel.apply(project)

    def _update_mission_geometry_controls(self) -> None:
        enabled = self.mission_geometry_enabled.isChecked()
        self.orbit_panel.setEnabled(enabled)
        self.sensor_panel.setEnabled(enabled)
        self.fmc_panel.setEnabled(enabled)

    def schedule_regeneration(self):
        """Explicitly start one background solve for the current project revision."""
        if not self._inputs_valid:
            self._set_solution_state(
                SolutionState.ERROR, "Fix invalid inputs before recalculating or exporting."
            )
            return
        if self.solution_state == SolutionState.CALCULATING:
            return
        self.debounce.stop()
        self._request_id += 1
        self._set_solution_state(
            SolutionState.CALCULATING,
            "CALCULATING — running mission pipeline in the background…",
        )
        self.regenerate()

    def regenerate(self):
        logger.debug(
            "Regenerating attitude solution (request_id=%d, revision=%d)",
            self._request_id,
            self._project_revision,
        )
        task = CalculationTask(self._request_id, deepcopy(self.project), self._project_revision)
        task.signals.complete.connect(self._calculated)
        self._tasks.append(task)
        self.pool.start(task)

    def _calculated(self, request_id, solution, error):
        self._tasks = [
            task
            for task in self._tasks
            if not (not hasattr(task, "kind") and task.request_id == request_id)
        ]
        if request_id != self._request_id:
            return
        if error:
            logger.error(
                "Calculation failed for request %d: %s", request_id, error.splitlines()[-1]
            )
            self._set_solution_state(
                SolutionState.ERROR,
                "Calculation failed — " + error.splitlines()[-1],
                error.splitlines()[-1],
            )
            self.project_summary.update_project(self.project, None, None, None)
            return

        # The tuple branch is retained only for third-party v3 callers invoking
        # this private slot directly; background workers always return MissionSolution.
        if isinstance(solution, MissionSolution):
            if not solution.belongs_to(str(self._project_revision), str(request_id)):
                logger.info("Discarded stale mission result for request %d", request_id)
                return
            self.mission_solution = solution
            self.solution = solution.programmed_attitude
            self.adcs_solution = solution.adcs
        else:
            self.solution, self.adcs_solution = solution
            self.mission_solution = None
        self._solution_revision = self._project_revision
        if self.mission_solution is not None and self.mission_solution.errors:
            self._set_solution_state(
                SolutionState.ERROR,
                "Mission calculation returned a partial error — " + self.mission_solution.errors[0],
                self.mission_solution.errors[0],
            )
            return
        self.solution_state = SolutionState.CURRENT
        logger.info(
            "Attitude calculation completed for request %d (revision %d)",
            request_id,
            self._solution_revision,
        )
        published = self.mission_solution or self.solution
        self.viewer.set_solution(published)
        self.map_view.set_solution(self.mission_solution)
        self.plots.set_solution(published, self.project.limits)
        self.adcs_panel.set_solution(self.adcs_solution)
        self.timeline_widget.set_project(self.project)
        self.metrics_panel.set_solution(self.solution)
        self.timeline_widget.set_solution(self.solution)
        self.maneuver_list.set_solution(self.solution)
        presentation = (
            MissionPresentationModel(self.mission_solution)
            if self.mission_solution is not None
            else None
        )
        self.sensor_panel.set_presentation(presentation)
        self.fmc_panel.set_presentation(presentation)
        self.analysis_overview.set_solution(self.project, self.mission_solution)
        self.project_summary.update_project(
            self.project, self.solution, self.adcs_solution, self.mission_solution
        )
        if self.editor.maneuver:
            self.metrics_panel.set_maneuver(self.editor.maneuver)

        errors = sum(v.severity == Severity.ERROR for v in self.solution.constraint_violations)
        warnings = len(self.solution.warnings)
        if self.adcs_solution is not None:
            errors += sum(v.severity == Severity.ERROR for v in self.adcs_solution.violations)
            warnings += len(self.adcs_solution.warnings)

        if errors:
            text = f"CURRENT | {errors} Violation(s), {warnings} Warning(s)"
            style = f"QPushButton#statusBadge {{ background-color: {theme.ERROR_SURFACE}; color: {theme.STATUS_ERROR}; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid {theme.ERROR_BORDER}; }}"
        elif warnings:
            text = f"CURRENT | {warnings} Warning(s)"
            style = f"QPushButton#statusBadge {{ background-color: {theme.WARNING_SURFACE}; color: {theme.STATUS_WARNING}; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid {theme.WARNING_BORDER}; }}"
        else:
            text = "CURRENT | ALL CONSTRAINTS VALID"
            style = f"QPushButton#statusBadge {{ background-color: {theme.VALID_SURFACE}; color: {theme.STATUS_VALID}; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid {theme.VALID_BORDER}; }}"

        self.status_button.setText(text)
        self.status_button.setStyleSheet(style)
        enabled = not errors
        self.result_state_banner.setText(
            f"Current result · revision {self._solution_revision}"
            + (" · validation failed" if errors else " · warnings present" if warnings else "")
        )
        self.result_state_banner.setStyleSheet(
            f"background:{theme.VALID_SURFACE}; color:{theme.STATUS_VALID}; padding:5px 9px; border:1px solid {theme.VALID_BORDER};"
        )
        self.plots.setEnabled(True)
        self.map_view.setEnabled(True)
        self.viewer.setEnabled(True)
        self.adcs_panel.set_results_stale(False)
        self._update_export_actions(enabled)
        self._update_calculate_actions(SolutionState.CURRENT)
        self._time_changed(self.playback.time_s)

    def _set_solution_state(self, state: SolutionState, message: str, details: str = "") -> None:
        """Update validity messaging and every solution-dependent action together."""
        self.solution_state = state
        self.calculation_spinner.setVisible(state == SolutionState.CALCULATING)
        stale = self.solution is not None and state != SolutionState.CURRENT
        outdated = state != SolutionState.CURRENT
        if state == SolutionState.CALCULATING:
            badge, color, border = "CALCULATING", theme.TEXT_SECONDARY, theme.SURFACE_3
        elif state == SolutionState.ERROR:
            badge, color, border = "Invalid / calculation error", theme.STATUS_ERROR, theme.ERROR_BORDER
        elif state == SolutionState.STALE:
            badge, color, border = "STALE — mission inputs changed", theme.STATUS_WARNING, theme.WARNING_BORDER
        elif state == SolutionState.NO_SOLUTION:
            badge, color, border = "NO SOLUTION", theme.TEXT_SECONDARY, theme.SURFACE_3
        else:
            badge, color, border = "Current", theme.STATUS_VALID, theme.VALID_BORDER
        self.status_button.setText(badge)
        self.status_button.setToolTip(details or message)
        self.status_button.setStyleSheet(
            f"QPushButton#statusBadge {{ background-color: {theme.SURFACE_1}; color: "
            f"{color}; font-weight: bold; font-size: 11px; padding: 4px 12px; "
            f"border-radius: 4px; border: 1px solid {border}; }}"
        )
        self.result_state_banner.setText(
            message + (" Previous curves are shown dimmed." if stale else "")
        )
        self.result_state_banner.setStyleSheet(
            f"background:{theme.WARNING_SURFACE}; color:{theme.STATUS_WARNING}; padding:5px 9px; border:1px solid {theme.WARNING_BORDER};"
            if stale or state == SolutionState.ERROR
            else f"background:{theme.SURFACE_1}; color:{theme.TEXT_SECONDARY}; padding:5px 9px; border:1px solid {theme.SURFACE_3};"
        )
        # View-only interactions remain available for stale results and never
        # trigger a solve.  The banner/status badge communicates validity.
        have_previous = self.solution is not None
        self.plots.setEnabled(have_previous)
        self.viewer.setEnabled(have_previous)
        self.map_view.setEnabled(True)
        self.adcs_panel.set_results_stale(outdated)
        self._update_calculate_actions(state)
        if state in (SolutionState.NO_SOLUTION, SolutionState.ERROR):
            self.timeline_widget.set_solution(None)
            self.maneuver_list.set_solution(None)
            self.metrics_panel.set_solution(None)
            self.sensor_panel.set_presentation(None)
            self.fmc_panel.set_presentation(None)
            self.analysis_overview.set_solution(self.project, None)
            self.project_summary.update_project(self.project, None, None, None)
        self._update_export_actions(False)

    def _update_calculate_actions(self, state: SolutionState) -> None:
        action_text = (
            "Calculating…"
            if state == SolutionState.CALCULATING
            else "Recalculate"
            if state in (SolutionState.CURRENT, SolutionState.STALE)
            else "Calculate"
        )
        action_enabled = self._inputs_valid and state != SolutionState.CALCULATING
        for action_name in ("calculate_action", "analysis_calculate_action"):
            action = getattr(self, action_name, None)
            if action is not None:
                action.setText(action_text)
                action.setEnabled(action_enabled)

    def _is_current_solution(self, require_adcs: bool = False) -> bool:
        if (
            not self._inputs_valid
            or self.solution_state != SolutionState.CURRENT
            or self.solution is None
            or self._solution_revision != self._project_revision
            or self.solution.has_errors
            or (self.mission_solution is not None and bool(self.mission_solution.errors))
        ):
            return False
        try:
            self.solution.validate_arrays()
            if self.adcs_solution is not None:
                self.adcs_solution.validate_arrays()
        except ValueError as exc:
            self.status_button.setToolTip(str(exc))
            return False
        if require_adcs:
            return self.adcs_solution is not None and not self.adcs_solution.has_errors
        return self.adcs_solution is None or not self.adcs_solution.has_errors

    def _update_export_actions(self, enabled: typing.Optional[bool] = None) -> None:
        current = (
            self._is_current_solution()
            if enabled is None
            else bool(enabled and self._is_current_solution())
        )
        adcs_current = current and self.adcs_solution is not None
        for action_name in (
            "export_action",
            "export_csv_action",
            "toolbar_export_stk_action",
            "toolbar_export_csv_action",
        ):
            action = getattr(self, action_name, None)
            if action is not None:
                action.setEnabled(current)
        for action_name in (
            "export_adcs_csv_action",
            "export_adcs_summary_action",
            "export_engineering_action",
        ):
            action = getattr(self, action_name, None)
            if action is not None:
                action.setEnabled(adcs_current)
        if hasattr(self, "export_button"):
            self.export_button.setEnabled(current)
        if hasattr(self, "export_csv_button"):
            self.export_csv_button.setEnabled(current)
        for name in ("export_adcs_button", "export_summary_button"):
            button = getattr(self, name, None)
            if button is not None:
                button.setEnabled(adcs_current)
        if hasattr(self, "send_stk_action"):
            self.send_stk_action.setEnabled(current and stk_api_available())

    def _time_changed(self, value):
        if not self.slider.isSliderDown():
            self.slider.blockSignals(True)
            self.slider.setValue(round(10000 * value / max(self.playback.duration_s, 1e-12)))
            self.slider.blockSignals(False)
        self.time_label.setText(f"MET {value:.2f} s / {self.playback.duration_s:.2f} s")
        if self.mission_solution is not None and self.mission_solution.orbit is not None:
            orbit = self.mission_solution.orbit
            index = int(np.clip(np.searchsorted(orbit.time_s, value), 0, len(orbit.time_s) - 1))
            stamp = orbit.datetime_utc[index].strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            self.mission_telemetry.setText(
                f"UTC {stamp} | Lat {orbit.lat_deg[index]:+.2f}° | "
                f"Lon: {orbit.lon_deg[index]:+.2f}° | Alt: {orbit.alt_m[index] / 1000.0:.1f} km"
            )
        else:
            self.mission_telemetry.setText(f"MET {value:.2f} s | UTC —")
        self.viewer.set_time(value)
        self.map_view.set_time(value)
        self.plots.set_time(value)
        self.timeline_widget.set_time(value)

    def _show_status(self):
        if self.solution_state != SolutionState.CURRENT:
            QMessageBox.warning(
                self,
                "Calculation status",
                self.result_state_banner.text()
                + "\n\n"
                + (self.status_button.toolTip() or "No current result"),
            )
            return
        if self.solution is None:
            QMessageBox.warning(
                self, "Calculation status", self.status_button.toolTip() or "No valid solution"
            )
            return
        details = [
            f"{v.severity.value} @ {v.time_s:.6g}s — {v.message}"
            for v in self.solution.constraint_violations
        ]
        details += [
            f"{e.severity.value} @ {e.time_s:.6g}s — {e.message}"
            for e in self.solution.events
            if e.severity != Severity.INFO
        ]
        if self.adcs_solution is not None:
            details += [
                f"{event.severity.value} @ {event.time_s:.6g}s — {event.message}"
                for event in self.adcs_solution.events
                if event.severity != Severity.INFO
            ]
        QMessageBox.information(
            self,
            "Validation details",
            "\n".join(details)
            if details
            else "The solution is kinematically valid with no constraint violations.",
        )

    def new_project(self):
        if not self._confirm_replace_modified_project():
            return
        logger.info("Initializing new default project")
        self.project = Project(
            maneuvers=[HoldManeuver("Nominal hold", duration_s=120)],
            program_mode=ProgramMode.SEQUENTIAL,
        )
        self.project_path = None
        self._project_replaced()
        self._dirty = False
        self.load_into_ui()

    def open_project(self):
        if not self._confirm_replace_modified_project():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Open attitude project", "", "Attitude Project (*.attproj.json)"
        )
        if path:
            self._load_path(Path(path))

    def _load_path(self, path: Path):
        previous = self.project
        previous_path, previous_dirty = self.project_path, self._dirty
        try:
            self.project = load_project(path)
            # Loading the form is a fallible step; preserve the old document until it succeeds.
            self.load_into_ui()
            self.project_path = path
            self._project_replaced()
            self._dirty = False
            self.load_into_ui()
            if self.project.external_input_warnings:
                warning = "\n".join(self.project.external_input_warnings)
                self._set_solution_state(
                    SolutionState.NO_SOLUTION,
                    "NO SOLUTION — external CSV changed; press Calculate after review.",
                    warning,
                )
                self.statusBar().showMessage(self.project.external_input_warnings[0], 10000)
                if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                    QMessageBox.warning(self, "External CSV changed", warning)
            logger.info("Successfully opened project from %s", path)
        except Exception as exc:  # noqa: BLE001 - GUI action boundary
            logger.error("Failed to load project from %s: %s", path, exc)
            self.project = previous
            self.project_path, self._dirty = previous_path, previous_dirty
            self.load_into_ui()
            QMessageBox.critical(self, "Open failed", str(exc))

    def load_example(self):
        if not self._confirm_replace_modified_project():
            return
        self._load_path(resource_path("examples", "eo_pendulum_fmc.attproj.json"))
        self.project_path = None

    def _project_replaced(self) -> None:
        """Invalidate calculations and studies when the document identity changes."""
        self.debounce.stop()
        self._inputs_valid = True
        self._project_revision += 1
        self._request_id += 1
        self._smax_request_id += 1
        for kind in self._study_ids:
            self._study_ids[kind] += 1
        self._study_revisions = {"monte_carlo": None, "optimization": None}
        self.monte_carlo_result = None
        self.optimization_result = None
        self.mission_solution = None
        self.solution = None
        self.adcs_solution = None
        self._solution_revision = None
        self.plots.clear_solution()
        self.map_view.set_solution(None)
        self.viewer.set_solution(None)
        self.analysis_overview.set_solution(self.project, None)
        self.sensor_panel.set_presentation(None)
        self.fmc_panel.set_presentation(None)
        self.adcs_panel.set_solution(None)
        for kind in self._study_ids:
            getattr(self.adcs_panel, kind).set_error("No study for the current project.")
        self._set_solution_state(
            SolutionState.NO_SOLUTION,
            "NO SOLUTION — project inputs loaded; press Calculate.",
        )

    def save(self):
        if not self._inputs_valid:
            QMessageBox.warning(
                self, "Save blocked", "Fix invalid inputs before saving the project."
            )
            return False
        if self.project_path is None:
            return self.save_as()
        try:
            self.project_path = save_project(self.project_path, self.project)
            self._dirty = False
            self.setWindowTitle(f"STK Attitude Designer — {self.project.config.project_name}")
            self.statusBar().showMessage(f"Saved {self.project_path}", 4000)
            return True
        except Exception as exc:  # noqa: BLE001 - GUI action boundary
            QMessageBox.critical(self, "Save failed", str(exc))
            return False

    def save_as(self):
        if not self._inputs_valid:
            QMessageBox.warning(
                self, "Save blocked", "Fix invalid inputs before saving the project."
            )
            return False
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save attitude project",
            f"{self.project.config.project_name}.attproj.json",
            "Attitude Project (*.attproj.json)",
        )
        if not self._inputs_valid:
            QMessageBox.warning(
                self,
                "Save blocked",
                "Inputs changed while choosing the file; fix them before saving.",
            )
            return False
        if path:
            try:
                self.project_path = save_project(path, self.project)
                logger.info("Saved project to %s", self.project_path)
            except Exception as exc:  # noqa: BLE001 - GUI file operation boundary
                logger.error("Failed to save project to %s: %s", path, exc)
                QMessageBox.critical(self, "Save failed", str(exc))
                return False
            self._dirty = False
            self.setWindowTitle(f"STK Attitude Designer — {self.project.config.project_name}")
            return True
        return False

    def _confirm_replace_modified_project(self) -> bool:
        if not self._dirty:
            return True
        result = QMessageBox.question(
            self,
            "Unsaved project changes",
            "Save changes before replacing the current project?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if result == QMessageBox.StandardButton.Cancel:
            return False
        if result == QMessageBox.StandardButton.Save:
            return bool(self.save())
        return True

    def export_stk(self, skip_dialog: bool = False):
        if not self._is_current_solution():
            return

        export_final = False
        # Show pre-export verification dialog unless offscreen/testing
        if not skip_dialog and os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            exportable_mission = (
                self.mission_solution
                if self.project.mission_geometry.enabled
                and self.mission_solution is not None
                and self.mission_solution.final_attitude is not None
                else None
            )
            dialog = PreExportDialog(
                self.project,
                self.solution,
                self,
                mission_solution=exportable_mission,
            )
            from PySide6.QtWidgets import QDialog

            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            export_final = dialog.export_final_attitude

        suffix = "final_attitude" if export_final else "attitude"
        suggested = f"{self.project.config.project_name.replace(' ', '_')}_{suffix}.a"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export STK 13 attitude", suggested, "STK Attitude (*.a)"
        )
        if not path or not self._is_current_solution():
            return
        try:
            if export_final:
                report = write_mission_attitude_file(
                    path, self.project.config, self.mission_solution
                )
            else:
                report = write_attitude_file(path, self.project.config, self.solution)
            logger.info(
                "Exported STK attitude file to %s (%d samples)", report.path, report.sample_count
            )
            QMessageBox.information(
                self,
                "STK attitude successfully exported",
                f"Path: {report.path}\nSamples: {report.sample_count:,}\nTime span: {report.start_time_s:g} – {report.end_time_s:g} s\n"
                f"Maximum quaternion norm error: {report.max_quaternion_norm_error:.3e}\nWarnings: {report.warning_count}",
            )
        except Exception as exc:  # noqa: BLE001 - GUI action boundary
            logger.error("Failed to export STK attitude to %s: %s", path, exc)
            QMessageBox.critical(self, "Export failed", str(exc))

    def export_csv(self):
        if not self._is_current_solution():
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", f"{self.project.config.project_name}.csv", "CSV (*.csv)"
        )
        if path and self._is_current_solution():
            try:
                write_csv(path, self.solution)
                logger.info("Exported attitude kinematics CSV to %s", path)
            except Exception as exc:  # noqa: BLE001 - GUI action boundary
                logger.error("Failed to export CSV to %s: %s", path, exc)
                QMessageBox.critical(self, "Export failed", str(exc))

    def export_adcs_csv(self):
        if not self._is_current_solution(require_adcs=True):
            QMessageBox.warning(self, "ADCS export", "Enable Preliminary ADCS and calculate first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export ADCS CSV",
            f"{self.project.config.project_name}_adcs.csv",
            "CSV (*.csv)",
        )
        if path and self._is_current_solution(require_adcs=True):
            try:
                write_adcs_csv(path, self.adcs_solution)
            except Exception as exc:  # noqa: BLE001 - GUI action boundary
                QMessageBox.critical(self, "ADCS export failed", str(exc))

    def export_adcs_summary(self):
        if not self._is_current_solution(require_adcs=True):
            QMessageBox.warning(self, "ADCS export", "Enable Preliminary ADCS and calculate first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export ADCS summary",
            f"{self.project.config.project_name}_adcs.json",
            "JSON (*.json)",
        )
        if path and self._is_current_solution(require_adcs=True):
            try:
                write_adcs_summary_json(path, self.adcs_solution)
            except Exception as exc:  # noqa: BLE001 - GUI file operation boundary
                QMessageBox.critical(self, "Export failed", str(exc))

    def export_engineering_summary(self):
        if not self._is_current_solution(require_adcs=True):
            QMessageBox.warning(
                self, "Engineering summary", "Enable Preliminary ADCS and calculate first."
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export engineering summary",
            f"{self.project.config.project_name}_summary.md",
            "Markdown (*.md)",
        )
        if path and self._is_current_solution(require_adcs=True):
            try:
                write_engineering_summary(
                    path, self.project, self.solution, self.adcs_solution, self.monte_carlo_result
                )
            except Exception as exc:  # noqa: BLE001 - GUI file operation boundary
                QMessageBox.critical(self, "Export failed", str(exc))

    def run_s_max(self) -> None:
        mission = self.mission_solution
        if (
            self.solution_state != SolutionState.CURRENT
            or mission is None
            or mission.orbit is None
            or mission.fmc is None
            or self.project.sensor is None
            or self.project.fmc is None
        ):
            self.fmc_panel.set_s_max(None, "calculate a current mission first")
            return
        self._smax_request_id += 1
        request_id = self._smax_request_id
        self.fmc_panel.calculate_s_max.setEnabled(False)
        self.fmc_panel.set_s_max(None, "calculating…")
        task = StudyTask(
            "s_max",
            request_id,
            maximum_feasible_slowdown,
            mission.orbit,
            mission.fmc.nominal_geometry.body_to_vvlh,
            self.project.sensor,
            self.project.fmc,
            deepcopy(self.project.adcs),
            deepcopy(self.project.limits),
        )
        task.signals.complete.connect(self._smax_complete)
        self._tasks.append(task)
        self.pool.start(task)

    def _smax_complete(self, _kind: str, request_id: int, result, error: str) -> None:
        self._tasks = [
            task
            for task in self._tasks
            if not (getattr(task, "kind", "") == "s_max" and task.request_id == request_id)
        ]
        if request_id != self._smax_request_id:
            return
        self.fmc_panel.calculate_s_max.setEnabled(True)
        if error:
            self.fmc_panel.set_s_max(None, error.splitlines()[-1])
            return
        self.fmc_panel.set_s_max(result.max_feasible_s, result.message)

    def run_monte_carlo(self, config):
        if not self._is_current_solution():
            self.adcs_panel.monte_carlo.set_error("Calculate the attitude first.")
            return
        self._study_ids["monte_carlo"] += 1
        request_id = self._study_ids["monte_carlo"]
        self._study_revisions["monte_carlo"] = self._project_revision
        self.adcs_panel.monte_carlo.set_busy(True)
        task = StudyTask(
            "monte_carlo",
            request_id,
            run_monte_carlo,
            self.solution,
            deepcopy(self.project.adcs),
            config,
            self.project.config.boresight_axis,
        )
        task.signals.complete.connect(self._study_complete)
        self._tasks.append(task)
        self.pool.start(task)

    def run_optimization(self, objective):
        if not self._is_current_solution():
            self.adcs_panel.optimization.set_error("Calculate the current project first.")
            return
        self._study_ids["optimization"] += 1
        request_id = self._study_ids["optimization"]
        self._study_revisions["optimization"] = self._project_revision
        self.adcs_panel.optimization.set_busy(True)
        task = StudyTask(
            "optimization", request_id, optimize_project, deepcopy(self.project), objective
        )
        task.signals.complete.connect(self._study_complete)
        self._tasks.append(task)
        self.pool.start(task)

    def _cancel_study(self, kind: str):
        self._study_ids[kind] += 1
        panel = (
            self.adcs_panel.monte_carlo if kind == "monte_carlo" else self.adcs_panel.optimization
        )
        if self._study_revisions[kind] != self._project_revision:
            panel.set_error("Study result belongs to an outdated project revision.")
            return
        panel.set_busy(False)

    def _study_complete(self, kind: str, request_id: int, result, error: str):
        self._tasks = [
            task
            for task in self._tasks
            if not (getattr(task, "kind", "") == kind and task.request_id == request_id)
        ]
        if (
            request_id != self._study_ids[kind]
            or self._study_revisions[kind] != self._project_revision
        ):
            return
        panel = (
            self.adcs_panel.monte_carlo if kind == "monte_carlo" else self.adcs_panel.optimization
        )
        if error:
            panel.set_error(error.splitlines()[-1])
            return
        if kind == "monte_carlo":
            self.monte_carlo_result = result
        else:
            self.optimization_result = result
        panel.set_result(result)

    def apply_optimization(self):
        if (
            self.optimization_result is None
            or not self.optimization_result.feasible
            or self._study_revisions["optimization"] != self._project_revision
        ):
            return
        self.project = deepcopy(self.optimization_result.optimized_project)
        self._project_replaced()
        self._dirty = True
        self.load_into_ui()

    def send_to_stk(self):
        if not self._is_current_solution():
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save attitude before sending to STK",
            f"{self.project.config.project_name.replace(' ', '_')}_attitude.a",
            "STK Attitude (*.a)",
        )
        if not path:
            return
        satellite_path, accepted = QInputDialog.getText(
            self, "Send to STK 13", "Satellite object path", text="*/Satellite/Satellite1"
        )
        if not accepted or not satellite_path.strip() or not self._is_current_solution():
            return
        try:
            report = write_attitude_file(path, self.project.config, self.solution)
            send_attitude_to_stk(report.path, satellite_path.strip())
            QMessageBox.information(self, "Send to STK", f"Loaded {report.path} into STK.")
        except Exception as exc:  # noqa: BLE001 - optional external API boundary
            QMessageBox.critical(self, "Send to STK failed", str(exc))

    def reset_layout(self):
        self.main_split.setSizes([190, 1330])
        self.maneuver_split.setSizes([160, 330, 180])

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "navigation"):
            apply_responsive_state(self, event.size().width())

    def load_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load spacecraft model",
            "",
            "3D Models (*.stl *.obj *.ply *.vtk *.vtp *.glb *.gltf);;All files (*)",
        )
        if path:
            self.project.model_path = path
            self._mark_display_dirty()
            warning = self.viewer.set_model(
                path, self.project.model_alignment_ypr_deg, self.project.adcs.geometry
            )
            if warning:
                QMessageBox.warning(self, "Model fallback", warning)

    def use_bundled_model(self):
        self.project.model_path = ""
        self._mark_display_dirty()
        self.viewer.set_model("", self.project.model_alignment_ypr_deg, self.project.adcs.geometry)

    def _mark_display_dirty(self):
        self._dirty = True
        self.setWindowTitle(f"STK Attitude Designer — {self.project.config.project_name} *")

    def edit_model_alignment(self):
        values = list(self.project.model_alignment_ypr_deg)
        for i, axis in enumerate(("Yaw", "Pitch", "Roll")):
            value, accepted = QInputDialog.getDouble(
                self,
                "Display-only model alignment",
                f"{axis} offset [deg]",
                values[i],
                -360,
                360,
                3,
            )
            if not accepted:
                return
            values[i] = value
        self.project.model_alignment_ypr_deg = values
        self.viewer.alignment = values
        self._mark_display_dirty()

    def show_conventions(self):
        QMessageBox.information(
            self,
            "Attitude Conventions & Scientific Background",
            "1. STK 321 Yaw-Pitch-Roll Sequence:\n"
            "   Extrinsic rotation: R = Rx(roll) * Ry(pitch) * Rz(yaw).\n\n"
            "2. Quaternions:\n"
            "   Ordered as [q1, q2, q3, q4] where q4 is the scalar component.\n"
            "   Transforms reference coordinates into body-fixed coordinates.\n\n"
            "3. Body Angular Rates vs Euler Angle Rates:\n"
            "   Euler rates (dφ/dt, dθ/dt, dψ/dt) are NOT equal to spacecraft body rates (p, q, r)\n"
            "   when multiple axes are rotating simultaneously due to kinematic frame transport:\n"
            "   p = dφ/dt * cos(θ)*cos(ψ) + dθ/dt * sin(ψ)\n"
            "   q = -dφ/dt * cos(θ)*sin(ψ) + dθ/dt * cos(ψ)\n"
            "   r = dφ/dt * sin(θ) + dψ/dt\n\n"
            "4. STK Attitude Designer computes exact body rates directly from the SO(3) Lie algebra matrix logarithm.",
        )

    def show_about(self):
        from .. import __version__

        QMessageBox.about(
            self,
            "About STK Attitude Designer",
            f"STK Attitude Designer {__version__}\n"
            "Attitude profile synthesis, fast preliminary rigid-body and reaction-wheel analysis,\n"
            "payload/power trade studies, and STK 13 compliant .a generation.",
        )

    def keyPressEvent(self, event):
        focus = self.focusWidget()
        if (
            event.key() == Qt.Key.Key_Space
            and focus
            and not hasattr(focus, "value")
            and not isinstance(focus, QLabel)
        ):
            (self.playback.pause if self.playback.timer.isActive() else self.playback.play)()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Home:
            self.playback.set_time(0)
            event.accept()
            return
        super().keyPressEvent(event)

    def open_log_file(self):
        log_path = get_log_file_path()
        if log_path and log_path.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_path.resolve())))
        else:
            QMessageBox.information(
                self,
                "Log File",
                f"No log file found or active yet at:\n{log_path if log_path else 'Default logs path'}",
            )

    def _restore_settings(self):
        settings = QSettings("OpenAI", "STK Attitude Designer")
        geometry = settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        main_split = settings.value("workflow/main_split")
        if main_split:
            self.main_split.restoreState(main_split)
        maneuver_split = settings.value("workflow/maneuver_split")
        if maneuver_split:
            self.maneuver_split.restoreState(maneuver_split)

    def closeEvent(self, event):
        # Offscreen test teardown must remain non-interactive; the real desktop
        # application always protects a modified document on close.
        if (
            os.environ.get("QT_QPA_PLATFORM") != "offscreen"
            and not self._confirm_replace_modified_project()
        ):
            event.ignore()
            return
        settings = QSettings("OpenAI", "STK Attitude Designer")
        settings.setValue("geometry", self.saveGeometry())
        settings.setValue("workflow/main_split", self.main_split.saveState())
        settings.setValue("workflow/maneuver_split", self.maneuver_split.saveState())
        self.debounce.stop()
        self._request_id += 1
        for study in self._study_ids:
            self._study_ids[study] += 1
        self._tasks.clear()
        self.playback.pause()
        self.pool.waitForDone(250)
        logger.info("MainWindow closed cleanly.")
        super().closeEvent(event)
