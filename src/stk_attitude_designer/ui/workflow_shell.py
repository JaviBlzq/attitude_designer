"""Responsive main-window assembly organized around the mission workflow."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from ..adcs.config import AnalysisFidelity
from ..viewer import AttitudeViewer
from . import theme
from .adcs_panel import AdcsPanel
from .analysis_overview import AnalysisOverview
from .fmc_panel import FMCPanel
from .limits_panel import LimitsPanel
from .maneuver_editor import ManeuverEditor
from .maneuver_list import ManeuverList
from .map_2d_widget import GroundTrackMapWidget
from .metrics_panel import MetricsPanel
from .mission_panel import MissionPanel
from .orbit_panel import OrbitPanel
from .parameter_help import bind_parameter_help
from .plot_panel import PlotPanel
from .project_summary import ProjectSummaryWidget
from .sensor_panel import SensorPanel
from .timeline_widget import TimelineWidget
from .workflow_navigation import DEFAULT_ENTRIES, LegacyTabFacade, WorkflowNavigation


class WorkflowStack(QStackedWidget):
    """A stack whose hidden engineering pages cannot dictate window size."""

    def sizeHint(self) -> QSize:
        return QSize(960, 640)

    def minimumSizeHint(self) -> QSize:
        return QSize(520, 360)


def _scroll_page(title: str, *widgets: QWidget) -> QWidget:
    contents = QWidget()
    contents.setProperty("workflowPage", True)
    contents.setMaximumWidth(820)
    body = QVBoxLayout(contents)
    body.setContentsMargins(18, 10, 18, 18)
    body.setSpacing(8)
    heading = QLabel(title)
    heading.setObjectName("pageTitle")
    heading.setStyleSheet("font-size:16px; font-weight:600;")
    body.addWidget(heading)
    for widget in widgets:
        body.addWidget(widget)
    body.addStretch()
    scroll = QScrollArea()
    scroll.setObjectName(f"{title.replace(' ', '')}Page")
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(contents)
    return scroll


def _plain_page(title: str, widget: QWidget) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 6, 8, 8)
    heading = QLabel(title)
    heading.setObjectName("pageTitle")
    heading.setStyleSheet("font-size:14px; font-weight:600;")
    layout.addWidget(heading)
    layout.addWidget(widget, 1)
    return page


def build_workflow_ui(window) -> None:
    """Populate ``window`` without owning project or solver state."""
    window.timeline_widget = TimelineWidget()
    window.timeline_widget.time_seek_requested.connect(window.playback.set_time)
    window.mission = MissionPanel()
    window.limits = LimitsPanel()
    window.maneuver_list = ManeuverList()
    window.editor = ManeuverEditor()
    window.metrics_panel = MetricsPanel()
    window.adcs_panel = AdcsPanel()
    window.orbit_panel = OrbitPanel()
    window.sensor_panel = SensorPanel()
    window.sensor_panel.attach_boresight_control(window.mission.boresight)
    window.fmc_panel = FMCPanel()
    window.mission_geometry_enabled = QCheckBox("Enable WGS84 mission geometry")
    window.mission_geometry_enabled.setObjectName("missionGeometryEnabled")

    def selection_changed(maneuver):
        window.editor.set_maneuver(maneuver)
        window.metrics_panel.set_maneuver(maneuver)
        window.timeline_widget.select_segment(maneuver.id if maneuver is not None else "")

    window.maneuver_list.selection_changed.connect(selection_changed)
    window.timeline_widget.segment_selected.connect(window.maneuver_list.select_by_id)
    for panel in (window.mission, window.maneuver_list, window.limits):
        panel.changed.connect(window._ui_changed)
    window.adcs_panel.changed.connect(window._ui_changed)
    window.mission_geometry_enabled.toggled.connect(window._ui_changed)
    window.orbit_panel.changed.connect(window._ui_changed)
    window.sensor_panel.changed.connect(window._ui_changed)
    window.fmc_panel.changed.connect(window._ui_changed)
    window.fmc_panel.s_max_requested.connect(window.run_s_max)
    window.adcs_panel.monte_carlo_requested.connect(window.run_monte_carlo)
    window.adcs_panel.monte_carlo_cancel_requested.connect(
        lambda: window._cancel_study("monte_carlo")
    )
    window.adcs_panel.optimization_requested.connect(window.run_optimization)
    window.adcs_panel.optimization_cancel_requested.connect(
        lambda: window._cancel_study("optimization")
    )
    window.adcs_panel.apply_optimization_requested.connect(window.apply_optimization)

    def editor_changed():
        window.metrics_panel.set_maneuver(window.editor.maneuver)
        if window.editor.maneuver is not None:
            window.maneuver_list.refresh_by_id(window.editor.maneuver.id)
        window.timeline_widget.set_project(window.project)
        window._ui_changed()

    window.editor.changed.connect(editor_changed)

    # Attitude programming stays a focused, vertically resizable workspace.
    attitude = QWidget()
    attitude_layout = QVBoxLayout(attitude)
    attitude_layout.setContentsMargins(8, 6, 8, 8)
    timeline_header = QHBoxLayout()
    window.program_mode_label = QLabel("Sequential Attitude Program")
    window.program_mode_label.setStyleSheet(f"font-weight:600; color:{theme.TEXT_SECONDARY};")
    timeline_header.addWidget(window.program_mode_label)
    timeline_header.addStretch()
    window.timeline_zoom_out = QPushButton("−")
    window.timeline_zoom_in = QPushButton("+")
    window.timeline_fit = QPushButton("Fit")
    window.timeline_zoom_out.clicked.connect(window.timeline_widget.zoom_out)
    window.timeline_zoom_in.clicked.connect(window.timeline_widget.zoom_in)
    window.timeline_fit.clicked.connect(window.timeline_widget.fit)
    for button in (window.timeline_zoom_out, window.timeline_zoom_in, window.timeline_fit):
        button.setMaximumWidth(44)
        timeline_header.addWidget(button)
    window.timeline_strip = QWidget()
    strip_layout = QVBoxLayout(window.timeline_strip)
    strip_layout.setContentsMargins(0, 0, 0, 0)
    strip_layout.addLayout(timeline_header)
    strip_layout.addWidget(window.timeline_widget)
    attitude_layout.addWidget(window.timeline_strip)
    window.maneuver_split = QSplitter(Qt.Orientation.Vertical)
    for widget in (window.maneuver_list, window.editor, window.metrics_panel):
        widget.setMinimumHeight(0)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Ignored)
        window.maneuver_split.addWidget(widget)
    window.maneuver_split.setSizes([160, 330, 180])
    attitude_layout.addWidget(window.maneuver_split, 1)

    window.plots = PlotPanel()
    window.map_view = GroundTrackMapWidget()
    window.viewer = AttitudeViewer()
    bind_parameter_help(window.viewer.spin_scale, "VI20")
    window.analysis_overview = AnalysisOverview()
    window.project_summary = ProjectSummaryWidget(window)

    mission_page = _scroll_page(
        "Mission",
        window.project_summary,
        window.mission,
        window.mission_geometry_enabled,
    )
    orbit_page = _scroll_page("Orbit", window.orbit_panel)
    sensor_page = _scroll_page("Sensor", window.sensor_panel)
    fmc_page = _scroll_page("Forward Motion Compensation", window.fmc_panel)
    plots_page = _plain_page("Attitude Plots", window.plots)
    map_page = _plain_page("Ground Map", window.map_view)
    viewer_page = _plain_page("Mission 3D", window.viewer)
    spacecraft_workspace = QWidget()
    spacecraft_layout = QVBoxLayout(spacecraft_workspace)
    spacecraft_layout.setContentsMargins(0, 0, 0, 0)
    spacecraft_layout.addWidget(window.limits)
    spacecraft_layout.addWidget(window.adcs_panel, 1)
    adcs_page = _plain_page("Spacecraft / ADCS", spacecraft_workspace)

    export_contents = QWidget()
    export_form = QVBoxLayout(export_contents)
    export_form.setContentsMargins(18, 14, 18, 14)
    export_form.addWidget(QLabel("Export current mission solution"))
    window.export_button = QPushButton("Export STK Attitude (.a)…")
    window.export_button.setObjectName("primaryButton")
    export_form.addWidget(window.export_button)
    window.export_csv_button = QPushButton("Export Attitude CSV…")
    window.export_adcs_button = QPushButton("Export ADCS CSV…")
    window.export_summary_button = QPushButton("Export Engineering Summary…")
    for button in (
        window.export_csv_button,
        window.export_adcs_button,
        window.export_summary_button,
    ):
        export_form.addWidget(button)
    export_form.addStretch()
    window.export_button.clicked.connect(window.export_stk)
    window.export_csv_button.clicked.connect(window.export_csv)
    window.export_adcs_button.clicked.connect(window.export_adcs_csv)
    window.export_summary_button.clicked.connect(window.export_engineering_summary)
    export_page = _scroll_page("Export", export_contents)

    window.workspace_stack = WorkflowStack()
    window.workspace_stack.setObjectName("workflowWorkspace")
    pages = {
        "mission": mission_page,
        "orbit": orbit_page,
        "attitude": attitude,
        "sensor": sensor_page,
        "fmc": fmc_page,
        "overview": window.analysis_overview,
        "plots": plots_page,
        "ground_map": map_page,
        "mission_3d": viewer_page,
        "adcs": adcs_page,
        "export": export_page,
    }
    window._workspace_pages = {}
    for key, page in pages.items():
        page.setMinimumSize(0, 0)
        page.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        window._workspace_pages[key] = window.workspace_stack.addWidget(page)

    window.navigation = WorkflowNavigation()
    window._navigation_entries = DEFAULT_ENTRIES
    window.workspace_title = QLabel("Mission")
    window.workspace_title.setStyleSheet("font-size:13px; font-weight:600;")

    def select_page(key: str) -> None:
        routed = key
        if key == "spacecraft":
            routed = "adcs"
            window.adcs_panel.tabs.setCurrentIndex(0)
        elif key == "reaction_wheels":
            routed = "adcs"
            window.adcs_panel.tabs.setCurrentIndex(1)
        elif key == "timeline":
            routed = "attitude"
        window.limits.setVisible(key == "spacecraft")
        if routed in window._workspace_pages:
            window.workspace_stack.setCurrentIndex(window._workspace_pages[routed])
        label = next((entry.label for entry in window._navigation_entries if entry.key == key), key)
        window.workspace_title.setText(label)
        window.playback_bar.setVisible(
            key in {"timeline", "overview", "plots", "ground_map", "mission_3d", "adcs"}
        )

    window._select_workflow_page = select_page
    window.navigation.page_requested.connect(select_page)

    window.main_split = QSplitter(Qt.Orientation.Horizontal)
    window.main_split.addWidget(window.navigation)
    window.main_split.addWidget(window.workspace_stack)
    window.main_split.setSizes([190, 1330])
    window.main_split.setStretchFactor(0, 0)
    window.main_split.setStretchFactor(1, 1)
    window.main_split.setCollapsible(0, False)
    window.main_split.setCollapsible(1, False)

    # One compact cursor/controller is shared by every analysis consumer.
    window.playback_bar = QWidget()
    playback_layout = QHBoxLayout(window.playback_bar)
    playback_layout.setContentsMargins(6, 3, 6, 3)
    playback_layout.setSpacing(5)
    window.start_btn = QPushButton("Start")
    window.step_back_btn = QPushButton("Step back")
    window.play_btn = QPushButton("Play")
    window.pause_btn = QPushButton("Pause")
    window.step_fwd_btn = QPushButton("Step forward")
    window.stop_btn = QPushButton("Stop")
    for button in (
        window.start_btn,
        window.step_back_btn,
        window.play_btn,
        window.pause_btn,
        window.step_fwd_btn,
        window.stop_btn,
    ):
        playback_layout.addWidget(button)
    window.slider = QSlider(Qt.Orientation.Horizontal)
    window.slider.setRange(0, 10000)
    playback_layout.addWidget(window.slider, 1)
    window.time_label = QLabel("MET 0.00 s / 120.00 s")
    window.time_label.setStyleSheet("font-family:Consolas, monospace; min-width:145px;")
    playback_layout.addWidget(window.time_label)
    window.speed = QComboBox()
    window.speed.addItems(["0.25x", "0.5x", "1x", "2x", "4x"])
    window.speed.setCurrentText("1x")
    playback_layout.addWidget(window.speed)
    window.loop = QCheckBox("Loop")
    playback_layout.addWidget(window.loop)
    window.start_btn.clicked.connect(lambda: window.playback.set_time(0))
    window.step_back_btn.clicked.connect(
        lambda: window.playback.set_time(max(0.0, window.playback.time_s - 1.0))
    )
    window.play_btn.clicked.connect(window.playback.play)
    window.pause_btn.clicked.connect(window.playback.pause)
    window.step_fwd_btn.clicked.connect(
        lambda: window.playback.set_time(
            min(window.playback.duration_s, window.playback.time_s + 1.0)
        )
    )
    window.stop_btn.clicked.connect(window.playback.stop)
    window.slider.valueChanged.connect(
        lambda value: window.playback.set_time(window.playback.duration_s * value / 10000)
    )
    window.speed.currentTextChanged.connect(
        lambda text: setattr(window.playback, "speed", float(text[:-1]))
    )
    window.loop.toggled.connect(lambda value: setattr(window.playback, "loop", value))

    # Header contains location and view density only; global actions live in the toolbar.
    header = QWidget()
    header_layout = QHBoxLayout(header)
    header_layout.setContentsMargins(6, 2, 6, 2)
    header_layout.addWidget(window.workspace_title)
    header_layout.addStretch()
    window.mode_tabs = QTabBar()
    window.mode_tabs.setObjectName("analysisModeTabs")
    window.mode_tabs.addTab("Basic")
    window.mode_tabs.addTab("Advanced")
    window.mode_tabs.setExpanding(False)
    window.mode_tabs.currentChanged.connect(window._set_analysis_mode)
    header_layout.addWidget(window.mode_tabs)
    header_layout.addWidget(QLabel("Fidelity"))
    window.basic_fidelity = QComboBox()
    window.basic_fidelity.addItems([mode.value for mode in AnalysisFidelity])
    window.basic_fidelity.currentTextChanged.connect(window._basic_fidelity_changed)
    window.adcs_panel.fidelity.currentTextChanged.connect(window._advanced_fidelity_changed)
    header_layout.addWidget(window.basic_fidelity)

    window.result_state_banner = QLabel("No calculated result")
    window.result_state_banner.setObjectName("resultStateBanner")
    window.result_state_banner.setWordWrap(True)

    status = QWidget()
    status_layout = QHBoxLayout(status)
    status_layout.setContentsMargins(6, 3, 6, 3)
    window.calculation_spinner = QProgressBar()
    window.calculation_spinner.setRange(0, 0)
    window.calculation_spinner.setTextVisible(False)
    window.calculation_spinner.setMaximumWidth(48)
    window.calculation_spinner.setVisible(False)
    window.status_button = QPushButton("No solution")
    window.status_button.setObjectName("statusBadge")
    window.status_button.clicked.connect(window._show_status)
    window.mission_telemetry = QLabel("MET — | UTC —")
    window.mission_telemetry.setStyleSheet(f"font-family:Consolas, monospace; color:{theme.TEXT_SECONDARY};")
    status_layout.addWidget(window.calculation_spinner)
    status_layout.addWidget(window.status_button)
    status_layout.addStretch()
    status_layout.addWidget(window.mission_telemetry)

    root = QWidget()
    root.setObjectName("workflowRoot")
    layout = QVBoxLayout(root)
    layout.setContentsMargins(4, 4, 4, 4)
    layout.setSpacing(3)
    layout.addWidget(header)
    layout.addWidget(window.result_state_banner)
    layout.addWidget(window.main_split, 1)
    layout.addWidget(window.playback_bar)
    layout.addWidget(status)
    window.setCentralWidget(root)

    window.left_tabs = LegacyTabFacade(
        4,
        lambda index: window.navigation.set_current_page(
            ("attitude", "orbit", "spacecraft", "adcs")[index]
        ),
    )
    window.analysis_tabs = LegacyTabFacade(
        3,
        lambda index: window.navigation.set_current_page(("plots", "adcs", "ground_map")[index]),
        ("ATTITUDE", "ADCS / PAYLOAD / POWER", "2D GROUND VIEW"),
    )
    window.navigation.set_current_page("mission")
    select_page("mission")


def apply_responsive_state(window, width: int) -> None:
    compact = width < 1500
    window.navigation.set_compact(compact)
    window.mission_telemetry.setVisible(width >= 1180)
    window.loop.setVisible(width >= 1050)
