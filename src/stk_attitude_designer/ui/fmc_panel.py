"""Forward Motion Compensation controls and read-only mission diagnostics."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..domain.fmc import FMCConfig, FMCMode
from ..domain.project import Project
from . import theme
from .mission_presentation import MissionPresentationModel, StatusBadge
from .parameter_help import bind_parameter_help


class FMCPanel(QGroupBox):
    changed = Signal()
    s_max_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__("Forward Motion Compensation", parent)
        root = QVBoxLayout(self)
        self.enabled = QCheckBox("Enable Forward Motion Compensation")
        root.addWidget(self.enabled)

        modes = QHBoxLayout()
        self.off_radio = QRadioButton("Off")
        self.slowdown_radio = QRadioButton("Slowdown Factor")
        self.ground_lock_radio = QRadioButton("Ground Lock")
        self.mode_group = QButtonGroup(self)
        for widget in (self.off_radio, self.slowdown_radio, self.ground_lock_radio):
            self.mode_group.addButton(widget)
            modes.addWidget(widget)
        root.addLayout(modes)

        slowdown = QHBoxLayout()
        slowdown.addWidget(QLabel("Requested slowdown"))
        self.slowdown_slider = QSlider(Qt.Orientation.Horizontal)
        self.slowdown_slider.setRange(0, 100)
        self.slowdown_spin = QDoubleSpinBox()
        self.slowdown_spin.setRange(0.0, 1.0)
        self.slowdown_spin.setSingleStep(0.01)
        self.slowdown_spin.setDecimals(3)
        slowdown.addWidget(self.slowdown_slider, 1)
        slowdown.addWidget(self.slowdown_spin)
        root.addLayout(slowdown)
        self.speed_fraction_label = QLabel("Ground speed: 30.0% of nominal")
        root.addWidget(self.speed_fraction_label)
        self.integration_multiplier_label = QLabel("Optical integration multiplier: 3.33×")
        root.addWidget(self.integration_multiplier_label)

        self.advanced_group = QGroupBox("Advanced interval and constraints")
        form = QFormLayout(self.advanced_group)
        self.start_time = self._spin(0.0, 1e7, 10.0, " s")
        self.end_time = self._spin(0.001, 1e7, 40.0, " s")
        self.transition_time = self._spin(0.001, 1e6, 3.0, " s")
        self.max_off_nadir = self._spin(0.01, 89.9, 30.0, "°")
        form.addRow("Start", self.start_time)
        form.addRow("End", self.end_time)
        form.addRow("Transition ramp", self.transition_time)
        form.addRow("Max off-nadir", self.max_off_nadir)
        root.addWidget(self.advanced_group)

        self.diagnostics = QLabel("Nominal: — | Desired: — | Achieved: — | Residual: —")
        self.diagnostics.setWordWrap(True)
        root.addWidget(self.diagnostics)

        badges = QHBoxLayout()
        self.geometry_badge = QLabel("Geometry N/A")
        self.adcs_badge = QLabel("ADCS N/A")
        self.combined_badge = QLabel("Combined N/A")
        for badge in (self.geometry_badge, self.adcs_badge, self.combined_badge):
            badges.addWidget(badge)
        root.addLayout(badges)
        self.limiting_constraint = QLabel("Limiting constraint: —")
        self.limiting_constraint.setWordWrap(True)
        root.addWidget(self.limiting_constraint)

        search = QHBoxLayout()
        self.s_max_label = QLabel("Maximum feasible s_max: —")
        self.calculate_s_max = QPushButton("⚡ Auto-Calculate s_max")
        self.apply_s_max = QPushButton("Apply s_max")
        self.apply_s_max.setEnabled(False)
        search.addWidget(self.s_max_label, 1)
        search.addWidget(self.calculate_s_max)
        search.addWidget(self.apply_s_max)
        root.addLayout(search)
        self._s_max: Optional[float] = None

        bind_parameter_help(self.off_radio, "FMC01")
        bind_parameter_help(self.slowdown_spin, "FMC02")
        bind_parameter_help(self.ground_lock_radio, "FMC03")
        bind_parameter_help(self.start_time, "FMC04")
        bind_parameter_help(self.transition_time, "FMC05")
        bind_parameter_help(self.max_off_nadir, "FMC06")
        bind_parameter_help(self.diagnostics, "FMC07")
        bind_parameter_help(self.s_max_label, "FMC08")

        self.enabled.toggled.connect(self._mode_changed)
        self.off_radio.toggled.connect(self._mode_changed)
        self.slowdown_radio.toggled.connect(self._mode_changed)
        self.ground_lock_radio.toggled.connect(self._mode_changed)
        self.slowdown_slider.valueChanged.connect(self._slider_changed)
        self.slowdown_spin.valueChanged.connect(self._spin_changed)
        for widget in (self.start_time, self.end_time, self.transition_time, self.max_off_nadir):
            widget.valueChanged.connect(self.changed.emit)
        self.calculate_s_max.clicked.connect(self.s_max_requested.emit)
        self.apply_s_max.clicked.connect(self._apply_recommendation)
        self.enabled.setChecked(True)
        self.slowdown_radio.setChecked(True)
        self.slowdown_slider.setValue(70)
        self._mode_changed()
        self.set_advanced_mode(False)

    @staticmethod
    def _spin(low, high, value, suffix):
        widget = QDoubleSpinBox()
        widget.setRange(low, high)
        widget.setDecimals(3)
        widget.setValue(value)
        widget.setSuffix(suffix)
        return widget

    def _mode(self) -> FMCMode:
        if self.ground_lock_radio.isChecked():
            return FMCMode.GROUND_LOCK
        if self.slowdown_radio.isChecked():
            return FMCMode.SLOWDOWN
        return FMCMode.OFF

    def _mode_changed(self, *_):
        active = self.enabled.isChecked() and self._mode() == FMCMode.SLOWDOWN
        self.slowdown_slider.setEnabled(active)
        self.slowdown_spin.setEnabled(active)
        lock = self.enabled.isChecked() and self._mode() == FMCMode.GROUND_LOCK
        self.speed_fraction_label.setText(
            "Stationary Ground Intercept"
            if lock
            else f"Ground speed: {100.0 * (1.0 - self.slowdown_spin.value()):.1f}% of nominal"
        )
        fraction = 0.0 if lock else max(0.0, 1.0 - self.slowdown_spin.value())
        self.integration_multiplier_label.setText(
            "Optical integration multiplier: ∞ (Ground Lock)"
            if fraction == 0.0
            else f"Optical integration multiplier: {1.0 / fraction:.2f}×"
        )
        self.changed.emit()

    def _slider_changed(self, value: int):
        self.slowdown_spin.blockSignals(True)
        self.slowdown_spin.setValue(value / 100.0)
        self.slowdown_spin.blockSignals(False)
        self.speed_fraction_label.setText(f"Ground speed: {100 - value:.1f}% of nominal")
        fraction = max(0.0, 1.0 - value / 100.0)
        self.integration_multiplier_label.setText(
            "Optical integration multiplier: ∞"
            if fraction == 0.0
            else f"Optical integration multiplier: {1.0 / fraction:.2f}×"
        )
        self.changed.emit()

    def _spin_changed(self, value: float):
        self.slowdown_slider.blockSignals(True)
        self.slowdown_slider.setValue(round(100 * value))
        self.slowdown_slider.blockSignals(False)
        self.speed_fraction_label.setText(f"Ground speed: {100.0 * (1.0 - value):.1f}% of nominal")
        fraction = max(0.0, 1.0 - value)
        self.integration_multiplier_label.setText(
            "Optical integration multiplier: ∞"
            if fraction == 0.0
            else f"Optical integration multiplier: {1.0 / fraction:.2f}×"
        )
        self.changed.emit()

    def load(self, config: Optional[FMCConfig], duration_s: float) -> None:
        config = config or FMCConfig(
            enabled=False,
            mode=FMCMode.OFF,
            start_time_s=0.0,
            end_time_s=duration_s,
            transition_time_s=min(3.0, duration_s / 2.0),
        )
        widgets = self.findChildren(QWidget)
        for widget in widgets:
            widget.blockSignals(True)
        self.enabled.setChecked(config.enabled)
        self.off_radio.setChecked(config.mode == FMCMode.OFF)
        self.slowdown_radio.setChecked(config.mode == FMCMode.SLOWDOWN)
        self.ground_lock_radio.setChecked(config.mode == FMCMode.GROUND_LOCK)
        self.slowdown_slider.setValue(round(100 * config.slowdown_factor))
        self.slowdown_spin.setValue(config.slowdown_factor)
        self.start_time.setValue(config.start_time_s)
        self.end_time.setValue(config.end_time_s)
        self.transition_time.setValue(config.transition_time_s)
        self.max_off_nadir.setValue(config.max_off_nadir_deg)
        for widget in widgets:
            widget.blockSignals(False)
        self._mode_changed()
        self.set_s_max(None)

    def apply(self, project: Project) -> None:
        project.fmc = FMCConfig(
            enabled=self.enabled.isChecked(),
            mode=self._mode(),
            slowdown_factor=self.slowdown_spin.value(),
            start_time_s=self.start_time.value(),
            end_time_s=self.end_time.value(),
            transition_time_s=self.transition_time.value(),
            max_off_nadir_deg=self.max_off_nadir.value(),
        )

    @staticmethod
    def _style_badge(label: QLabel, prefix: str, badge: StatusBadge) -> None:
        label.setText(f"{prefix} {badge.text}")
        label.setStyleSheet(
            f"background:{badge.color}; color:{theme.TEXT_PRIMARY}; padding:2px 5px; border-radius:3px;"
        )

    def set_presentation(self, model: Optional[MissionPresentationModel]) -> None:
        if model is None:
            self.diagnostics.setText("Nominal: — | Desired: — | Achieved: — | Residual: —")
            badges = (StatusBadge("N/A", theme.TEXT_MUTED),) * 3
            self.limiting_constraint.setText("Limiting constraint: —")
        else:
            self.diagnostics.setText(
                f"Nominal: {model.nominal_ground_speed_str} | "
                f"Desired: {model.desired_ground_speed_str} | "
                f"Achieved: {model.achieved_ground_speed_str} | "
                f"Residual: {model.residual_speed_str}"
            )
            badges = model.tri_state_badges
            self.limiting_constraint.setText(
                f"Limiting constraint: {model.limiting_constraint_str}"
            )
        self._style_badge(self.geometry_badge, "Geometry", badges[0])
        self._style_badge(self.adcs_badge, "ADCS", badges[1])
        self._style_badge(self.combined_badge, "Combined", badges[2])

    def set_s_max(self, value: Optional[float], message: str = "") -> None:
        self._s_max = value
        self.s_max_label.setText(
            f"Maximum feasible s_max: {100.0 * value:.1f}%"
            if value is not None
            else f"Maximum feasible s_max: {message or '—'}"
        )
        self.apply_s_max.setEnabled(value is not None)

    def _apply_recommendation(self):
        if self._s_max is not None:
            self.slowdown_spin.setValue(self._s_max)

    def set_advanced_mode(self, advanced: bool) -> None:
        self.advanced_group.setVisible(advanced)
