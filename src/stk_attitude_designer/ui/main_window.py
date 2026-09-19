"""Main desktop window and application orchestration."""

from __future__ import annotations

import typing

import logging
import os
import traceback
from copy import deepcopy
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QTabBar,
    QTabWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..adcs.config import AnalysisFidelity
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
from ..viewer import AttitudeViewer, PlaybackController
from .adcs_panel import AdcsPanel
from .export_dialog import PreExportDialog
from .form_edits import merge_form_edits
from .fmc_panel import FMCPanel
from .limits_panel import LimitsPanel
from .maneuver_editor import ManeuverEditor
from .maneuver_list import ManeuverList
from .metrics_panel import MetricsPanel
from .mission_panel import MissionPanel
from .mission_presentation import MissionPresentationModel
from .map_2d_widget import GroundTrackMapWidget
from .orbit_panel import OrbitPanel
from .parameter_help import bind_parameter_help, install_parameter_help
from .plot_panel import PlotPanel
from .project_summary import ProjectSummaryWidget
from .sensor_panel import SensorPanel
from .solution_state import SolutionState
from .theme import APP_STYLESHEET
from .timeline_widget import TimelineWidget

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
        self.schedule_regeneration()

    def _build_ui(self):
        # 1. Left panels
        self.timeline_widget = TimelineWidget()
        self.timeline_widget.time_seek_requested.connect(self.playback.set_time)

        self.mission = MissionPanel()
        self.limits = LimitsPanel()
        self.maneuver_list = ManeuverList()
        self.editor = ManeuverEditor()
        self.metrics_panel = MetricsPanel()
        self.adcs_panel = AdcsPanel()
        self.orbit_panel = OrbitPanel()
        self.sensor_panel = SensorPanel()
        self.fmc_panel = FMCPanel()
        self.mission_geometry_enabled = QCheckBox("Enable v4 Mission Geometry")

        # Connect list selection to editor and metrics
        def _on_selection(m):
            self.editor.set_maneuver(m)
            self.metrics_panel.set_maneuver(m)
            self.timeline_widget.select_segment(m.id if m is not None else "")

        self.maneuver_list.selection_changed.connect(_on_selection)
        self.timeline_widget.segment_selected.connect(self.maneuver_list.select_by_id)

        for panel in (self.mission, self.maneuver_list, self.limits):
            panel.changed.connect(self._ui_changed)
        self.adcs_panel.changed.connect(self._ui_changed)
        self.mission_geometry_enabled.toggled.connect(self._ui_changed)
        self.orbit_panel.changed.connect(self._ui_changed)
        self.sensor_panel.changed.connect(self._ui_changed)
        self.fmc_panel.changed.connect(self._ui_changed)
        self.fmc_panel.s_max_requested.connect(self.run_s_max)
        self.adcs_panel.monte_carlo_requested.connect(self.run_monte_carlo)
        self.adcs_panel.monte_carlo_cancel_requested.connect(
            lambda: self._cancel_study("monte_carlo")
        )
        self.adcs_panel.optimization_requested.connect(self.run_optimization)
        self.adcs_panel.optimization_cancel_requested.connect(
            lambda: self._cancel_study("optimization")
        )
        self.adcs_panel.apply_optimization_requested.connect(self.apply_optimization)

        def _on_editor_changed():
            self.metrics_panel.set_maneuver(self.editor.maneuver)
            if self.editor.maneuver is not None:
                self.maneuver_list.refresh_by_id(self.editor.maneuver.id)
            self.timeline_widget.set_project(self.project)
            self._ui_changed()

        self.editor.changed.connect(_on_editor_changed)

        # Tab 1: Timeline & Maneuvers
        tab_maneuvers = QWidget()
        tab_m_layout = QVBoxLayout(tab_maneuvers)
        tab_m_layout.setContentsMargins(4, 4, 4, 4)
        tab_m_layout.setSpacing(6)

        timeline_header = QHBoxLayout()
        self.program_mode_label = QLabel("Sequential Attitude Program")
        self.program_mode_label.setStyleSheet("font-weight:700; color:#38bdf8;")
        timeline_header.addWidget(self.program_mode_label)
        timeline_header.addStretch()
        self.timeline_zoom_out = QPushButton("−")
        self.timeline_zoom_out.setToolTip("Zoom out on the maneuver timeline")
        self.timeline_zoom_in = QPushButton("+")
        self.timeline_zoom_in.setToolTip("Zoom in around the playback cursor")
        self.timeline_fit = QPushButton("Fit")
        self.timeline_fit.setToolTip("Fit the complete scenario in the timeline")
        self.timeline_zoom_out.clicked.connect(self.timeline_widget.zoom_out)
        self.timeline_zoom_in.clicked.connect(self.timeline_widget.zoom_in)
        self.timeline_fit.clicked.connect(self.timeline_widget.fit)
        for button in (self.timeline_zoom_out, self.timeline_zoom_in, self.timeline_fit):
            button.setMaximumWidth(46)
            timeline_header.addWidget(button)
        self.timeline_strip = QWidget()
        timeline_strip_layout = QVBoxLayout(self.timeline_strip)
        timeline_strip_layout.setContentsMargins(6, 2, 6, 2)
        timeline_strip_layout.setSpacing(2)
        timeline_strip_layout.addLayout(timeline_header)
        timeline_strip_layout.addWidget(self.timeline_widget)

        maneuver_split = QSplitter(Qt.Orientation.Vertical)
        maneuver_split.addWidget(self.maneuver_list)
        maneuver_split.addWidget(self.editor)
        maneuver_split.addWidget(self.metrics_panel)
        maneuver_split.setSizes([180, 360, 200])
        for widget in (self.maneuver_list, self.editor, self.metrics_panel):
            widget.setMinimumHeight(0)
            widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        tab_m_layout.addWidget(maneuver_split, stretch=1)

        left_tabs = QTabWidget()
        left_tabs.addTab(tab_maneuvers, "Attitude Program")
        geometry_contents = QWidget()
        geometry_layout = QVBoxLayout(geometry_contents)
        geometry_layout.addWidget(self.mission)
        geometry_layout.addWidget(self.mission_geometry_enabled)
        geometry_layout.addWidget(self.orbit_panel)
        geometry_layout.addWidget(self.sensor_panel)
        geometry_layout.addWidget(self.fmc_panel)
        geometry_layout.addStretch()
        geometry_scroll = QScrollArea()
        geometry_scroll.setWidgetResizable(True)
        geometry_scroll.setWidget(geometry_contents)
        left_tabs.addTab(geometry_scroll, "Mission Geometry")

        spacecraft_contents = QWidget()
        spacecraft_layout = QVBoxLayout(spacecraft_contents)
        spacecraft_layout.addWidget(self.limits)
        open_adcs = QPushButton("Open Spacecraft / ADCS workspace")
        open_adcs.clicked.connect(lambda: analysis_tabs.setCurrentIndex(1))
        spacecraft_layout.addWidget(open_adcs)
        spacecraft_layout.addStretch()
        spacecraft_scroll = QScrollArea()
        spacecraft_scroll.setWidgetResizable(True)
        spacecraft_scroll.setWidget(spacecraft_contents)
        left_tabs.addTab(spacecraft_scroll, "Spacecraft & ADCS")

        studies = QWidget()
        studies_layout = QVBoxLayout(studies)
        studies_layout.addWidget(QLabel("Mission studies run from the ADCS workspace."))
        for label, page in (("Open Optimization", 3), ("Open Monte Carlo", 4)):
            button = QPushButton(label)
            button.clicked.connect(
                lambda checked=False, index=page: (
                    analysis_tabs.setCurrentIndex(1),
                    self.adcs_panel.tabs.setCurrentIndex(index),
                )
            )
            studies_layout.addWidget(button)
        studies_layout.addStretch()
        left_tabs.addTab(studies, "Mission Studies")

        # 2. Center: Project Summary Bar + Attitude and ADCS workspaces
        self.plots = PlotPanel()
        self.map_view = GroundTrackMapWidget()
        analysis_tabs = QTabWidget()
        analysis_tabs.addTab(self.plots, "ATTITUDE")
        analysis_tabs.addTab(self.adcs_panel, "ADCS / PAYLOAD / POWER")
        analysis_tabs.addTab(self.map_view, "2D GROUND VIEW")

        self.project_summary = ProjectSummaryWidget(self)

        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(4)
        center_layout.addWidget(self.project_summary)
        self.result_state_banner = QLabel("No calculated result")
        self.result_state_banner.setWordWrap(True)
        self.result_state_banner.setObjectName("resultStateBanner")
        center_layout.addWidget(self.result_state_banner)
        center_layout.addWidget(analysis_tabs, stretch=1)

        # 3. Right: Auxiliary 3D Viewer
        self.viewer = AttitudeViewer()
        bind_parameter_help(self.viewer.spin_scale, "VI20")

        # 4. Main 3-Pane Splitter
        main_split = QSplitter(Qt.Orientation.Horizontal)
        main_split.addWidget(left_tabs)
        main_split.addWidget(center_widget)
        main_split.addWidget(self.viewer)
        main_split.setSizes([460, 640, 420])
        main_split.setCollapsible(0, False)
        main_split.setCollapsible(1, False)
        main_split.setCollapsible(2, True)
        for widget, minimum in ((left_tabs, 260), (center_widget, 420), (self.viewer, 190)):
            widget.setMinimumWidth(minimum)
            widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)

        # 5. Playback Controls Bar
        self.start_btn = QPushButton("⏮")
        self.start_btn.setToolTip("Jump to start (Home)")
        self.start_btn.setFixedWidth(32)

        self.step_back_btn = QPushButton("◀")
        self.step_back_btn.setToolTip("Step backward 1s")
        self.step_back_btn.setFixedWidth(30)

        self.play_btn = QPushButton("▶ Play")
        self.play_btn.setToolTip("Play attitude simulation (Space)")
        self.play_btn.setFixedWidth(70)

        self.pause_btn = QPushButton("⏸ Pause")
        self.pause_btn.setToolTip("Pause playback (Space)")
        self.pause_btn.setFixedWidth(70)

        self.step_fwd_btn = QPushButton("▶")
        self.step_fwd_btn.setToolTip("Step forward 1s")
        self.step_fwd_btn.setFixedWidth(30)

        self.stop_btn = QPushButton("⏹ Stop")
        self.stop_btn.setToolTip("Stop and reset to 0s")
        self.stop_btn.setFixedWidth(65)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 10000)
        self.slider.setToolTip("Scrub attitude playback time")

        self.time_label = QLabel("t = 0.00 s / 120.00 s")
        self.time_label.setStyleSheet(
            "font-family: monospace; font-size: 11px; font-weight: bold; min-width: 135px;"
        )

        self.mission_telemetry = QLabel("UTC: — | Lat: — | Lon: — | Alt: —")
        self.mission_telemetry.setStyleSheet("font-family: monospace; font-size: 10px;")

        self.speed = QComboBox()
        self.speed.addItems(["0.25x", "0.5x", "1x", "2x", "4x", "10x", "100x"])
        self.speed.setCurrentText("1x")
        self.speed.setToolTip("Playback playback rate multiplier")
        self.speed.setFixedWidth(65)

        self.loop = QCheckBox("Loop")
        self.loop.setToolTip("Loop playback when reaching end of timeline")

        self.status_button = QPushButton("Calculating…")
        self.status_button.setObjectName("statusBadge")
        self.status_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_button.setStyleSheet(
            "QPushButton#statusBadge { background-color: #334155; color: #94a3b8; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid #475569; }"
        )

        self.export_button = QPushButton("Export STK .a…")
        self.export_button.setObjectName("exportSTK")
        self.export_button.setStyleSheet(
            "QPushButton#exportSTK { background-color: #2563eb; color: #ffffff; font-weight: bold; font-size: 11px; padding: 4px 14px; border-radius: 4px; border: 1px solid #3b82f6; }"
            "QPushButton#exportSTK:hover { background-color: #1d4ed8; }"
            "QPushButton#exportSTK:disabled { background-color: #1e293b; color: #64748b; border: 1px solid #334155; }"
        )
        self.calculation_spinner = QProgressBar()
        self.calculation_spinner.setRange(0, 0)
        self.calculation_spinner.setMaximumWidth(54)
        self.calculation_spinner.setTextVisible(False)
        self.calculation_spinner.setVisible(False)

        controls = QHBoxLayout()
        controls.setContentsMargins(6, 4, 6, 4)
        controls.setSpacing(6)
        for w in (
            self.start_btn,
            self.step_back_btn,
            self.play_btn,
            self.pause_btn,
            self.step_fwd_btn,
            self.stop_btn,
            self.slider,
            self.time_label,
            self.mission_telemetry,
            self.speed,
            self.loop,
            self.calculation_spinner,
            self.status_button,
            self.export_button,
        ):
            controls.addWidget(w)

        self.start_btn.clicked.connect(lambda: self.playback.set_time(0))
        self.step_back_btn.clicked.connect(
            lambda: self.playback.set_time(max(0.0, self.playback.time_s - 1.0))
        )
        self.play_btn.clicked.connect(self.playback.play)
        self.pause_btn.clicked.connect(self.playback.pause)
        self.step_fwd_btn.clicked.connect(
            lambda: self.playback.set_time(
                min(self.playback.duration_s, self.playback.time_s + 1.0)
            )
        )
        self.stop_btn.clicked.connect(self.playback.stop)
        self.slider.valueChanged.connect(
            lambda v: self.playback.set_time(self.playback.duration_s * v / 10000)
        )
        self.speed.currentTextChanged.connect(
            lambda x: setattr(self.playback, "speed", float(x[:-1]))
        )
        self.loop.toggled.connect(lambda x: setattr(self.playback, "loop", x))
        self.status_button.clicked.connect(self._show_status)
        self.export_button.clicked.connect(self.export_stk)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        layout.addWidget(main_split, stretch=1)
        # The program is a first-class engineering result.  A full-width strip
        # keeps temporal relationships readable while the inspector stays in
        # the left pane.
        layout.addWidget(self.timeline_strip)
        layout.addLayout(controls)
        self.setCentralWidget(root)

        self.main_split = main_split
        self.analysis_tabs = analysis_tabs
        self.left_tabs = left_tabs
        self.maneuver_split = maneuver_split

        self.mode_tabs = QTabBar()
        self.mode_tabs.setObjectName("analysisModeTabs")
        self.mode_tabs.addTab("Basic Analysis · Análisis Básico")
        self.mode_tabs.addTab("Advanced Analysis · Análisis Avanzado")
        self.mode_tabs.setExpanding(True)
        self.mode_tabs.setAccessibleName("Analysis workspace")
        self.mode_tabs.currentChanged.connect(self._set_analysis_mode)
        mode_bar = QWidget()
        mode_layout = QHBoxLayout(mode_bar)
        mode_layout.setContentsMargins(0, 0, 0, 0)
        mode_layout.addWidget(self.mode_tabs, 1)
        mode_layout.addWidget(QLabel("Calculation scope:"))
        self.basic_fidelity = QComboBox()
        self.basic_fidelity.addItems([mode.value for mode in AnalysisFidelity])
        self.basic_fidelity.setToolTip(
            "Kinematics computes attitude derivatives; Preliminary ADCS also evaluates loads, wheels, payload and power."
        )
        self.basic_fidelity.currentTextChanged.connect(self._basic_fidelity_changed)
        self.adcs_panel.fidelity.currentTextChanged.connect(self._advanced_fidelity_changed)
        mode_layout.addWidget(self.basic_fidelity)
        self.viewer_toggle = QPushButton("3D Viewer")
        self.viewer_toggle.setCheckable(True)
        self.viewer_toggle.setChecked(True)
        self.viewer_toggle.setToolTip("Show or collapse the auxiliary 3D attitude viewer")
        self.viewer_toggle.toggled.connect(self.viewer.setVisible)
        mode_layout.addWidget(self.viewer_toggle)
        layout.insertWidget(0, mode_bar)

    def _build_toolbar(self):
        tb = QToolBar("Main Operations", self)
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.addToolBar(tb)

        tb.addAction("New", self.new_project)
        tb.addAction("Open…", self.open_project)
        tb.addAction("Save", self.save)
        tb.addSeparator()

        presets_btn = QToolButton(self)
        presets_btn.setText("Load Preset ▾")
        presets_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        presets_menu = QMenu(presets_btn)
        for preset_name in PRESETS:
            act = presets_menu.addAction(preset_name)
            act.triggered.connect(lambda checked=False, name=preset_name: self.load_preset(name))
        presets_btn.setMenu(presets_menu)
        tb.addWidget(presets_btn)

        tb.addAction("Load Example", self.load_example)
        tb.addSeparator()

        tb.addAction("↻ Recalculate", self.schedule_regeneration)
        tb.addSeparator()

        self.toolbar_export_stk_action = tb.addAction("STK .a Export…", self.export_stk)
        self.toolbar_export_csv_action = tb.addAction("CSV Export…", self.export_csv)
        tb.addSeparator()

        # Spacer to push quick info to right
        spacer = QWidget()
        spacer.setSizePolicy(
            spacer.sizePolicy().horizontalPolicy().Expanding,
            spacer.sizePolicy().verticalPolicy().Preferred,
        )
        tb.addWidget(spacer)

        tb_status = QLabel(" STK .a export · local checks ")
        tb_status.setStyleSheet(
            "color: #10b981; font-weight: bold; font-size: 11px; background-color: #064e3b; padding: 2px 8px; border-radius: 3px;"
        )
        tb.addWidget(tb_status)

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
        for tab_index in (1, 2, 3):
            self.left_tabs.setTabVisible(tab_index, advanced)
        self.analysis_tabs.setTabVisible(1, advanced)
        self.analysis_tabs.setTabVisible(2, True)
        self.editor.set_basic_mode(not advanced)
        self.plots.set_basic_mode(not advanced)
        cols = (10, 11, 12, 13, 14)
        for c in cols:
            self.adcs_panel.wheels.table.setColumnHidden(c, not advanced)
        for control in (
            self.step_back_btn,
            self.step_fwd_btn,
            self.stop_btn,
            self.speed,
            self.loop,
        ):
            control.setVisible(advanced)
        if advanced:
            self.viewer.setVisible(True)
            self.main_split.setSizes([360, 760, 320])
        else:
            # Plots and the program are primary in Basic; 3D remains available
            # for playback, but deliberately receives the smallest share.
            self.main_split.setSizes([330, 760, 250])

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
        self.schedule_regeneration()
        self.statusBar().showMessage(f"Loaded preset: {preset_name}", 4000)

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
        # Invalidate immediately, before parsing or the debounce window.  A worker
        # for the previous revision must never make an edited project current.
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
            "Results out of date — validating inputs…",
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
        self.schedule_regeneration()

    def _apply_mission_geometry(self, project: Project) -> None:
        project.mission_geometry = MissionGeometryConfig(self.mission_geometry_enabled.isChecked())
        self.orbit_panel.apply(project)
        self.sensor_panel.apply(project)
        self.fmc_panel.apply(project)

    def schedule_regeneration(self):
        if not self._inputs_valid:
            self._set_solution_state(
                SolutionState.ERROR, "Fix invalid inputs before recalculating or exporting."
            )
            return
        self._request_id += 1
        self._set_solution_state(SolutionState.CALCULATING, "Recalculating current project…")
        self.debounce.start()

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
            text = f"✕ {errors} Violation(s), {warnings} Warning(s)"
            style = "QPushButton#statusBadge { background-color: #450a0a; color: #fca5a5; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid #ef4444; }"
        elif warnings:
            text = f"⚠ {warnings} Warning(s)"
            style = "QPushButton#statusBadge { background-color: #451a03; color: #fde68a; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid #f59e0b; }"
        else:
            text = "✓ ALL CONSTRAINTS VALID"
            style = "QPushButton#statusBadge { background-color: #064e3b; color: #6ee7b7; font-weight: bold; font-size: 11px; padding: 4px 12px; border-radius: 4px; border: 1px solid #10b981; }"

        self.status_button.setText(text)
        self.status_button.setStyleSheet(style)
        enabled = not errors
        self.result_state_banner.setText(
            f"Current result · revision {self._solution_revision}"
            + (" · validation failed" if errors else " · warnings present" if warnings else "")
        )
        self.result_state_banner.setStyleSheet(
            "background:#052e16; color:#86efac; padding:5px 9px; border:1px solid #166534;"
        )
        self.plots.setEnabled(True)
        self.map_view.setEnabled(True)
        self.viewer.setEnabled(True)
        self.adcs_panel.set_results_stale(False)
        self._update_export_actions(enabled)
        self._time_changed(self.playback.time_s)

    def _set_solution_state(self, state: SolutionState, message: str, details: str = "") -> None:
        """Update validity messaging and every solution-dependent action together."""
        self.solution_state = state
        self.calculation_spinner.setVisible(state == SolutionState.CALCULATING)
        stale = self.solution is not None and state != SolutionState.CURRENT
        outdated = state != SolutionState.CURRENT
        if state == SolutionState.CALCULATING:
            badge, color, border = "Recalculating…", "#cbd5e1", "#475569"
        elif state == SolutionState.ERROR:
            badge, color, border = "✕ Invalid / calculation error", "#fca5a5", "#ef4444"
        elif state == SolutionState.STALE:
            badge, color, border = "⚠ Results out of date", "#fde68a", "#f59e0b"
        elif state == SolutionState.NO_SOLUTION:
            badge, color, border = "No solution", "#cbd5e1", "#475569"
        else:
            badge, color, border = "Current", "#86efac", "#10b981"
        self.status_button.setText(badge)
        self.status_button.setToolTip(details or message)
        self.status_button.setStyleSheet(
            "QPushButton#statusBadge { background-color: #1e293b; color: "
            f"{color}; font-weight: bold; font-size: 11px; padding: 4px 12px; "
            f"border-radius: 4px; border: 1px solid {border}; }}"
        )
        self.result_state_banner.setText(
            message + (" Previous curves are shown dimmed." if stale else "")
        )
        self.result_state_banner.setStyleSheet(
            "background:#422006; color:#fde68a; padding:5px 9px; border:1px solid #a16207;"
            if stale or state == SolutionState.ERROR
            else "background:#1e293b; color:#cbd5e1; padding:5px 9px; border:1px solid #475569;"
        )
        self.plots.setEnabled(not outdated)
        self.viewer.setEnabled(not outdated)
        self.map_view.setEnabled(not outdated)
        self.adcs_panel.set_results_stale(outdated)
        if state in (SolutionState.NO_SOLUTION, SolutionState.ERROR):
            self.timeline_widget.set_solution(None)
            self.maneuver_list.set_solution(None)
            self.metrics_panel.set_solution(None)
            self.sensor_panel.set_presentation(None)
            self.fmc_panel.set_presentation(None)
            self.project_summary.update_project(self.project, None, None, None)
        self._update_export_actions(False)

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
        if hasattr(self, "send_stk_action"):
            self.send_stk_action.setEnabled(current and stk_api_available())

    def _time_changed(self, value):
        if not self.slider.isSliderDown():
            self.slider.blockSignals(True)
            self.slider.setValue(round(10000 * value / max(self.playback.duration_s, 1e-12)))
            self.slider.blockSignals(False)
        self.time_label.setText(f"t = {value:.2f} s / {self.playback.duration_s:.2f} s")
        if self.mission_solution is not None and self.mission_solution.orbit is not None:
            orbit = self.mission_solution.orbit
            index = int(np.clip(np.searchsorted(orbit.time_s, value), 0, len(orbit.time_s) - 1))
            stamp = orbit.datetime_utc[index].strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            self.mission_telemetry.setText(
                f"UTC: {stamp} | Lat: {orbit.lat_deg[index]:+.2f}° | "
                f"Lon: {orbit.lon_deg[index]:+.2f}° | Alt: {orbit.alt_m[index] / 1000.0:.1f} km"
            )
        else:
            self.mission_telemetry.setText("UTC: — | Lat: — | Lon: — | Alt: —")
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
        self.schedule_regeneration()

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
                    SolutionState.STALE,
                    "External CSV changed since the project was saved — recalculate explicitly.",
                    warning,
                )
                self.statusBar().showMessage(self.project.external_input_warnings[0], 10000)
                if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                    QMessageBox.warning(self, "External CSV changed", warning)
            else:
                self.schedule_regeneration()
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
        self.sensor_panel.set_presentation(None)
        self.fmc_panel.set_presentation(None)
        self.adcs_panel.set_solution(None)
        for kind in self._study_ids:
            getattr(self.adcs_panel, kind).set_error("No study for the current project.")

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
        self.schedule_regeneration()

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
        self.main_split.setSizes([460, 640, 420])
        self.maneuver_split.setSizes([180, 360, 200])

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
        geometry = QSettings("OpenAI", "STK Attitude Designer").value("geometry")
        if geometry:
            self.restoreGeometry(geometry)

    def closeEvent(self, event):
        # Offscreen test teardown must remain non-interactive; the real desktop
        # application always protects a modified document on close.
        if (
            os.environ.get("QT_QPA_PLATFORM") != "offscreen"
            and not self._confirm_replace_modified_project()
        ):
            event.ignore()
            return
        QSettings("OpenAI", "STK Attitude Designer").setValue("geometry", self.saveGeometry())
        self.debounce.stop()
        self._request_id += 1
        for study in self._study_ids:
            self._study_ids[study] += 1
        self._tasks.clear()
        self.playback.pause()
        self.pool.waitForDone(250)
        logger.info("MainWindow closed cleanly.")
        super().closeEvent(event)
