"""Embedded Matplotlib engineering plots with professional aerospace styling and synchronized controls."""

from __future__ import annotations

import typing

import matplotlib as mpl
import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .._compat import compat_zip as zip
from ..domain.limits import AttitudeLimits
from ..domain.mission import MissionSolution
from ..domain.solution import AttitudeSolution, EventType
from . import theme
from .analysis_overview import eclipse_samples, result_field, solution_field
from .parameter_help import bind_parameter_help
from .theme import (
    COLOR_DISCONTINUITY,
    COLOR_LIMIT,
    COLOR_PITCH,
    COLOR_ROLL,
    COLOR_YAW,
    SURFACE_2,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    apply_plot_theme,
)


class PlotPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.solution: typing.Optional[AttitudeSolution] = None
        self.mission_solution: typing.Optional[MissionSolution] = None
        self.limits: typing.Optional[AttitudeLimits] = None
        self.current_time = 0.0

        self.tabs = QTabWidget()
        self.canvases: list[FigureCanvasQTAgg] = []
        self.figures: list[Figure] = []
        self.axes: list[mpl.axes.Axes] = []
        self.cursors: list[typing.Optional[mpl.lines.Line2D]] = []
        self._backgrounds: list[typing.Optional[object]] = []
        self._dirty_pages = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        # Controls Header Bar
        controls = QHBoxLayout()
        controls.setContentsMargins(4, 2, 4, 2)
        controls.setSpacing(8)

        self.lbl_channels = QLabel("Channels:")
        self.lbl_channels.setStyleSheet(f"font-weight: 600; color: {TEXT_SECONDARY};")
        controls.addWidget(self.lbl_channels)

        self.chk_roll = QCheckBox("Roll / p / X")
        self.chk_roll.setChecked(True)
        self.chk_roll.setStyleSheet(f"color: {COLOR_ROLL}; font-weight: 600;")

        self.chk_pitch = QCheckBox("Pitch / q / Y")
        self.chk_pitch.setChecked(True)
        self.chk_pitch.setStyleSheet(f"color: {COLOR_PITCH}; font-weight: 600;")

        self.chk_yaw = QCheckBox("Yaw / r / Z")
        self.chk_yaw.setChecked(True)
        self.chk_yaw.setStyleSheet(f"color: {COLOR_YAW}; font-weight: 600;")

        self.axis_checks = [self.chk_roll, self.chk_pitch, self.chk_yaw]
        for chk in self.axis_checks:
            chk.toggled.connect(self._redraw)
            controls.addWidget(chk)

        controls.addSpacing(12)

        self.lbl_velocity_mode = QLabel("Rate:")
        controls.addWidget(self.lbl_velocity_mode)
        self.velocity_mode = QComboBox()
        self.velocity_mode.addItems(["Commanded YPR Rates", "Physical Body Rates (p/q/r)"])
        self.velocity_mode.currentIndexChanged.connect(self._redraw)
        controls.addWidget(self.velocity_mode)

        self.lbl_accel_mode = QLabel("Accel:")
        controls.addWidget(self.lbl_accel_mode)
        self.accel_mode = QComboBox()
        self.accel_mode.addItems(["Commanded YPR Accel", "Physical Body Accel"])
        self.accel_mode.currentIndexChanged.connect(self._redraw)
        controls.addWidget(self.accel_mode)

        self.lbl_body_mode = QLabel("Kinematics:")
        controls.addWidget(self.lbl_body_mode)
        self.body_mode = QComboBox()
        self.body_mode.addItems(["Body Rate (p/q/r)", "Body Acceleration", "Body Jerk"])
        self.body_mode.currentIndexChanged.connect(self._redraw)
        controls.addWidget(self.body_mode)

        controls.addStretch()

        self.btn_reset_zoom = QPushButton("Reset View")
        self.btn_reset_zoom.setToolTip("Reset plot view to full duration")
        self.btn_reset_zoom.clicked.connect(self._redraw)
        controls.addWidget(self.btn_reset_zoom)

        layout.addLayout(controls)
        layout.addWidget(self.tabs)

        # Plot Pages
        pages_config = [
            ("Angle", "Spacecraft Attitude Angles"),
            ("Angular Rate", "Angular Rates & Body Velocities"),
            ("Angular Acceleration", "Angular Accelerations"),
            ("Body Kinematics", "Physical Body Kinematics & Jerk"),
            ("Ground Motion", "Nominal, Desired & Achieved Ground Speeds"),
            ("FMC", "Effective FMC Slowdown"),
            ("RW Torque", "Reaction Wheel Torque Demand"),
            ("Battery SoC", "Battery state of charge"),
            ("Solar / Load Power", "Solar generation and load"),
            ("Pointing Error", "Closed-loop pointing error"),
            ("AOCS Mode", "AOCS mode timeline"),
            ("MTQ Dipole", "Magnetorquer dipole"),
        ]

        for page_index, (tab_name, _) in enumerate(pages_config):
            fig = Figure(figsize=(6, 3), tight_layout=True)
            canvas = FigureCanvasQTAgg(fig)
            ax = fig.add_subplot(111)
            apply_plot_theme(fig, ax)

            page = QWidget()
            p_layout = QVBoxLayout(page)
            p_layout.setContentsMargins(0, 0, 0, 0)
            p_layout.addWidget(canvas)

            self.tabs.addTab(page, tab_name)
            self.figures.append(fig)
            self.canvases.append(canvas)
            self.axes.append(ax)
            self.cursors.append(None)
            self._backgrounds.append(None)
            if page_index >= 7:
                self.tabs.setTabVisible(page_index, False)
            canvas.mpl_connect(
                "draw_event", lambda _event, index=page_index: self._cache_background(index)
            )
        self.tabs.currentChanged.connect(self._tab_changed)
        bind_parameter_help(self.chk_roll, "VI08")
        bind_parameter_help(self.chk_pitch, "VI09")
        bind_parameter_help(self.chk_yaw, "VI10")
        bind_parameter_help(self.velocity_mode, "VI11")
        bind_parameter_help(self.accel_mode, "VI12")
        bind_parameter_help(self.body_mode, "VI13")

    def set_basic_mode(self, basic: bool) -> None:
        """Keep the primary Angle/Rate workflow visible in the Basic workspace."""
        for widget in (self.lbl_accel_mode, self.accel_mode, self.lbl_body_mode, self.body_mode):
            widget.setVisible(not basic)
        self.tabs.setTabVisible(2, not basic)
        self.tabs.setTabVisible(3, not basic)
        for page in (4, 5, 6):
            self.tabs.setTabVisible(page, True)
        if basic and self.tabs.currentIndex() in (2, 3):
            self.tabs.setCurrentIndex(0)

    def set_solution(
        self,
        solution: typing.Union[AttitudeSolution, MissionSolution],
        limits: typing.Optional[AttitudeLimits] = None,
    ) -> None:
        if isinstance(solution, MissionSolution):
            self.mission_solution = solution
            self.solution = solution.programmed_attitude
        else:
            self.mission_solution = None
            self.solution = solution
        self.limits = limits
        if self.solution is not None:
            self._dirty_pages.update(range(len(self.axes)))
            for index, (_, channels, _) in enumerate(self._tier_pages(), 7):
                self.tabs.setTabVisible(index, bool(channels))
            self._redraw()
        else:
            self.clear_solution()

    def clear_solution(self) -> None:
        self.solution = None
        self.mission_solution = None
        for index in range(7, len(self.axes)):
            self.tabs.setTabVisible(index, False)
        for axis, canvas in zip(self.axes, self.canvases, strict=True):
            axis.clear()
            apply_plot_theme(canvas.figure, axis)
            axis.text(
                0.5,
                0.5,
                "No current result",
                transform=axis.transAxes,
                ha="center",
                va="center",
                color=TEXT_SECONDARY,
            )
            canvas.draw_idle()

    def _redraw(self, *_) -> None:
        """Invalidate plot data and rebuild only the currently visible page."""
        if self.solution is None:
            return
        self._dirty_pages.update(range(len(self.axes)))
        self._draw_page(self.tabs.currentIndex())

    def _datasets(self):
        s = self.solution
        velocity = s.ypr_rate_deg_s if self.velocity_mode.currentIndex() == 0 else s.body_rate_deg_s
        acceleration = (
            s.ypr_accel_deg_s2 if self.accel_mode.currentIndex() == 0 else s.body_accel_deg_s2
        )
        body_idx = self.body_mode.currentIndex()
        body_values = (s.body_rate_deg_s, s.body_accel_deg_s2, s.body_jerk_deg_s3)[body_idx]
        body_units = ("deg/s", "deg/s²", "deg/s³")[body_idx]

        rate_signals = (velocity[:, 0], velocity[:, 1], velocity[:, 2])
        accel_signals = (acceleration[:, 0], acceleration[:, 1], acceleration[:, 2])
        body_signals = (body_values[:, 0], body_values[:, 1], body_values[:, 2])
        rate_labels = (
            ("φ̇ (Roll)", "θ̇ (Pitch)", "ψ̇ (Yaw)")
            if self.velocity_mode.currentIndex() == 0
            else ("p (body X)", "q (body Y)", "r (body Z)")
        )
        accel_labels = (
            ("φ̈ (Roll)", "θ̈ (Pitch)", "ψ̈ (Yaw)")
            if self.accel_mode.currentIndex() == 0
            else ("ṗ (body X)", "q̇ (body Y)", "ṙ (body Z)")
        )
        if self.velocity_mode.currentIndex() == 1:
            rate_signals += (np.linalg.norm(velocity, axis=1),)
            rate_labels += ("‖ω‖",)
        if self.accel_mode.currentIndex() == 1:
            accel_signals += (np.linalg.norm(acceleration, axis=1),)
            accel_labels += ("‖α‖",)
        body_signals += (np.linalg.norm(body_values, axis=1),)
        body_labels = ("p (body X)", "q (body Y)", "r (body Z)", ("‖ω‖", "‖α‖", "‖jerk‖")[body_idx])

        datasets = [
            (
                (s.roll_deg, s.pitch_deg, s.yaw_deg),
                ("Roll", "Pitch", "Yaw"),
                "deg",
                "Attitude Angle",
            ),
            (
                rate_signals,
                rate_labels,
                "deg/s",
                "Angular Rate",
            ),
            (
                accel_signals,
                accel_labels,
                "deg/s²",
                "Angular Acceleration",
            ),
            (
                body_signals,
                body_labels,
                body_units,
                f"Body {('Rate', 'Accel', 'Jerk')[body_idx]}",
            ),
        ]
        mission = self.mission_solution
        empty = np.full(len(s.time_s), np.nan)
        if mission is not None and mission.fmc is not None:
            fmc = mission.fmc
            datasets.extend(
                [
                    (
                        (
                            fmc.nominal_ground_speed_m_s / 1000.0,
                            fmc.desired_ground_speed_m_s / 1000.0,
                            fmc.achieved_ground_speed_m_s / 1000.0,
                        ),
                        ("Nominal", "Desired", "Achieved"),
                        "km/s",
                        "Ground Speed",
                    ),
                    (
                        (fmc.effective_slowdown,),
                        ("Effective slowdown",),
                        "-",
                        "FMC Slowdown",
                    ),
                ]
            )
        else:
            datasets.extend(
                [
                    (
                        (empty, empty, empty),
                        ("Nominal", "Desired", "Achieved"),
                        "km/s",
                        "Ground Speed",
                    ),
                    ((empty,), ("Effective slowdown",), "-", "FMC Slowdown"),
                ]
            )
        if mission is not None and mission.adcs is not None:
            torque = tuple(
                mission.adcs.wheel_torque_Nm[:, index] * 1000.0
                for index in range(len(mission.adcs.wheel_names))
            )
            torque_labels = mission.adcs.wheel_names
        else:
            torque, torque_labels = (empty,), ("No ADCS data",)
        datasets.append((torque, torque_labels, "mN·m", "Wheel Torque"))
        return datasets

    def _tier_pages(self):
        time = self.solution.time_s
        source = self.mission_solution or self.solution
        power = solution_field(source, "power_soc")
        closed = solution_field(source, "closed_loop")
        power_time = result_field(power, "time_s", time)
        closed_time = result_field(closed, "time_s", time)
        modes = result_field(closed, "mode_history", [])
        mode_labels = list(dict.fromkeys(modes))
        dipole = np.asarray(result_field(closed, "mtq_dipole_Am2", []))

        def channels(result, definitions):
            series = []
            for key, label, factor in definitions:
                value = result_field(result, key)
                if value is not None and np.ndim(value) == 1 and np.size(value):
                    series.append((label, np.asarray(value) * factor))
            return series

        return (
            (power_time, channels(power, (("soc", "Battery SoC", 100),)), []),
            (power_time, channels(power, (
                ("solar_generation_W", "Solar generation", 1),
                ("total_power_W", "Load", 1),
            )), []),
            (closed_time, channels(closed, (
                ("ape_rad", "APE", 180 / np.pi),
                ("ake_rad", "AKE", 180 / np.pi),
            )), []),
            (closed_time, [("Mode", [mode_labels.index(mode) for mode in modes])] if mode_labels else [], mode_labels),
            (closed_time, list(zip(("X", "Y", "Z"), dipole.T)) if dipole.ndim == 2 and dipole.size else [], []),
        )

    def _draw_page(self, page_index: int) -> None:
        if self.solution is None or page_index < 0 or page_index >= len(self.axes):
            return
        s = self.solution
        ax = self.axes[page_index]
        fig = self.figures[page_index]
        canvas = self.canvases[page_index]
        time = s.time_s
        mode_labels = []
        if page_index < 7:
            signals, labels, unit, title_str = self._datasets()[page_index]
        else:
            time, channels, mode_labels = self._tier_pages()[page_index - 7]
            labels, signals = zip(*channels) if channels else ((), ())
            title_str, unit = (
                ("Battery SoC", "%"), ("Power", "W"), ("Pointing error", "deg"),
                ("AOCS mode", ""), ("MTQ dipole", "A·m²"),
            )[page_index - 7]
        ax.clear()
        apply_plot_theme(fig, ax)
        lines_plotted = 0
        colors = (COLOR_ROLL, COLOR_PITCH, COLOR_YAW, theme.TEXT_PRIMARY, theme.ACCENT_LIGHT, theme.COLOR_AUXILIARY)
        for index, (values, label) in enumerate(zip(signals, labels, strict=True)):
            color = colors[index % len(colors)]
            if len(values) == len(time) and (page_index >= 7 or index >= 3 or self.axis_checks[index].isChecked()):
                ax.plot(
                    time,
                    values,
                    drawstyle="steps-post" if mode_labels else "default",
                    label=label,
                    color=color,
                    linewidth=1.8 if index >= 3 else 1.5,
                )
                lines_plotted += 1

        disc_label_used = False
        for event in s.events:
            if event.type == EventType.IDEAL_DISCONTINUITY:
                ax.axvline(
                    event.time_s,
                    color=COLOR_DISCONTINUITY,
                    ls=":",
                    lw=1.2,
                    alpha=0.9,
                    label=("Ideal derivative discontinuity" if not disc_label_used else None),
                )
                disc_label_used = True
            elif event.type == EventType.SCAN_REVERSAL:
                ax.axvline(event.time_s, color=theme.COLOR_AUXILIARY, ls="--", lw=0.8, alpha=0.5)
            elif event.type in (EventType.MANEUVER_START, EventType.MANEUVER_END):
                ax.axvline(event.time_s, color=theme.TEXT_MUTED, ls=":", lw=0.6, alpha=0.6)

        if mode_labels:
            ax.set_yticks(range(len(mode_labels)), labels=mode_labels)
        if page_index in (7, 8):
            environment = solution_field(self.mission_solution or s, "environment_series")
            eclipse = np.asarray(eclipse_samples(environment))
            eclipse_time = result_field(environment, "time_s", s.time_s)
            if eclipse.ndim == 1 and eclipse.size and eclipse.size == len(eclipse_time):
                ax.fill_between(
                    eclipse_time, 0, np.clip(eclipse, 0, 1),
                    transform=ax.get_xaxis_transform(), step="post",
                    color=theme.TEXT_MUTED, alpha=0.25, label="Eclipse",
                )
        self._draw_limit(ax, page_index)
        ax.set_ylabel(f"{title_str} [{unit}]" if unit else title_str, color=TEXT_PRIMARY, fontsize=9, fontweight="bold")
        ax.set_xlabel("Time [s]", color=TEXT_SECONDARY, fontsize=9)
        if lines_plotted > 0:
            legend = ax.legend(
                loc="upper right", ncol=min(lines_plotted + 1, 4), fontsize=8, framealpha=0.7
            )
            legend.get_frame().set_facecolor(SURFACE_2)
            legend.get_frame().set_edgecolor(theme.SURFACE_3)
            for text in legend.get_texts():
                text.set_color(TEXT_PRIMARY)

        cursor = ax.axvline(self.current_time, color=theme.TEXT_PRIMARY, lw=1.2, alpha=0.9, animated=True)
        self.cursors[page_index] = cursor
        self._backgrounds[page_index] = None
        self._dirty_pages.discard(page_index)
        canvas.draw_idle()

    def _cache_background(self, page_index: int) -> None:
        cursor = self.cursors[page_index]
        if cursor is None or page_index != self.tabs.currentIndex():
            return
        canvas = self.canvases[page_index]
        ax = self.axes[page_index]
        self._backgrounds[page_index] = canvas.copy_from_bbox(ax.bbox)
        ax.draw_artist(cursor)

    def _tab_changed(self, page_index: int) -> None:
        if self.solution is None:
            return
        if page_index in self._dirty_pages:
            self._draw_page(page_index)
            return
        cursor = self.cursors[page_index]
        if cursor is not None:
            cursor.set_xdata([self.current_time, self.current_time])
        self.canvases[page_index].draw_idle()

    def _draw_limit(self, ax: mpl.axes.Axes, page_index: int) -> None:
        if self.limits is None:
            return
        setting = None
        if page_index == 1 and self.velocity_mode.currentIndex() == 1:
            setting = self.limits.max_body_rate_deg_s
        elif page_index == 2 and self.accel_mode.currentIndex() == 1:
            setting = self.limits.max_body_accel_deg_s2
        elif page_index == 3:
            setting = (
                self.limits.max_body_rate_deg_s,
                self.limits.max_body_accel_deg_s2,
                self.limits.max_body_jerk_deg_s3,
            )[self.body_mode.currentIndex()]

        if setting is not None and setting.enabled and setting.value > 0:
            ax.axhline(
                setting.value,
                color=COLOR_LIMIT,
                ls="--",
                lw=1.0,
                alpha=0.85,
                label=f"Limit ({setting.value:g})",
            )

    def set_time(self, value: float) -> None:
        self.current_time = value
        page_index = self.tabs.currentIndex()
        if page_index < 0 or page_index >= len(self.cursors):
            return
        cursor = self.cursors[page_index]
        if cursor is None:
            return
        cursor.set_xdata([value, value])
        background = self._backgrounds[page_index]
        canvas = self.canvases[page_index]
        ax = self.axes[page_index]
        if background is None:
            canvas.draw_idle()
            return
        canvas.restore_region(background)
        ax.draw_artist(cursor)
        canvas.blit(ax.bbox)
