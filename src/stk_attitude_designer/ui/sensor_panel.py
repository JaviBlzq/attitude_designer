"""Optical sensor configuration editor and computed-result readouts."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..domain.project import Project
from ..domain.sensor import SensorDefinition, SensorGeometryType
from . import theme
from .mission_presentation import MissionPresentationModel
from .parameter_help import bind_parameter_help


class SensorPanel(QGroupBox):
    changed = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__("Optical Sensor & Payload", parent)
        root = QVBoxLayout(self)
        modes = QHBoxLayout()
        self.rectangular_radio = QRadioButton("Rectangular FOV")
        self.conical_radio = QRadioButton("Conical FOV")
        self.geometry_group = QButtonGroup(self)
        self.geometry_group.addButton(self.rectangular_radio)
        self.geometry_group.addButton(self.conical_radio)
        modes.addWidget(self.rectangular_radio)
        modes.addWidget(self.conical_radio)
        root.addLayout(modes)

        self.form = QFormLayout()
        form = self.form
        self.cross_fov = self._spin(0.01, 179.99, 1.5, 3, "°")
        self.along_fov = self._spin(0.01, 179.99, 0.5, 3, "°")
        self.cone_half_angle = self._spin(0.005, 89.99, 5.0, 3, "°")
        self.conical_resolution = QSpinBox()
        self.conical_resolution.setRange(16, 360)
        self.conical_resolution.setValue(32)
        self.yaw = self._spin(-180.0, 180.0, 0.0, 3, "°")
        self.pitch = self._spin(-180.0, 180.0, 0.0, 3, "°")
        self.roll = self._spin(-180.0, 180.0, 0.0, 3, "°")
        self.offset_x = self._spin(-100.0, 100.0, 0.0, 3, " m")
        self.offset_y = self._spin(-100.0, 100.0, 0.0, 3, " m")
        self.offset_z = self._spin(-100.0, 100.0, 0.0, 3, " m")
        self.cross_label = QLabel("Across-track FOV")
        self.along_label = QLabel("Along-track FOV")
        self.cone_label = QLabel("Cone half-angle")
        self.resolution_label = QLabel("Perimeter rays")
        form.addRow(self.cross_label, self.cross_fov)
        form.addRow(self.along_label, self.along_fov)
        form.addRow(self.cone_label, self.cone_half_angle)
        form.addRow(self.resolution_label, self.conical_resolution)
        self.mount_rows = []
        for label, field in (
            ("Mount yaw", self.yaw),
            ("Mount pitch", self.pitch),
            ("Mount roll", self.roll),
            ("Offset X", self.offset_x),
            ("Offset Y", self.offset_y),
            ("Offset Z", self.offset_z),
        ):
            form.addRow(label, field)
            self.mount_rows.extend((form.labelForField(field), field))
        root.addLayout(form)

        self.swath_label = QLabel("Swath: — | Along-track: —")
        self.swath_label.setStyleSheet(f"color:{theme.STATUS_VALID}; font-weight:600;")
        root.addWidget(self.swath_label)

        bind_parameter_help(self.rectangular_radio, "SEN01")
        bind_parameter_help(self.cross_fov, "SEN02")
        bind_parameter_help(self.along_fov, "SEN03")
        bind_parameter_help(self.cone_half_angle, "SEN04")
        bind_parameter_help(self.yaw, "SEN05")
        bind_parameter_help(self.offset_x, "SEN06")

        self.rectangular_radio.toggled.connect(self._mode_changed)
        for widget in (
            self.cross_fov,
            self.along_fov,
            self.cone_half_angle,
            self.conical_resolution,
            self.yaw,
            self.pitch,
            self.roll,
            self.offset_x,
            self.offset_y,
            self.offset_z,
        ):
            widget.valueChanged.connect(self.changed)
        self.rectangular_radio.setChecked(True)
        self._mode_changed()
        self.set_advanced_mode(False)

    def attach_boresight_control(self, control: QComboBox) -> None:
        """Place the single project boresight editor in the sensor workflow."""
        self.boresight = control
        self.form.insertRow(0, "Boresight", control)

    def set_advanced_mode(self, advanced: bool) -> None:
        self._advanced_mode = advanced
        for widget in self.mount_rows:
            widget.setVisible(advanced)
        self.resolution_label.setVisible(advanced and self.conical_radio.isChecked())
        self.conical_resolution.setVisible(advanced and self.conical_radio.isChecked())

    @staticmethod
    def _spin(low, high, value, decimals, suffix):
        widget = QDoubleSpinBox()
        widget.setRange(low, high)
        widget.setDecimals(decimals)
        widget.setValue(value)
        widget.setSuffix(suffix)
        return widget

    def _mode_changed(self, *_):
        rectangular = self.rectangular_radio.isChecked()
        for widget in (self.cross_label, self.cross_fov, self.along_label, self.along_fov):
            widget.setVisible(rectangular)
        for widget in (
            self.cone_label,
            self.cone_half_angle,
        ):
            widget.setVisible(not rectangular)
        self.resolution_label.setVisible(not rectangular and getattr(self, "_advanced_mode", False))
        self.conical_resolution.setVisible(
            not rectangular and getattr(self, "_advanced_mode", False)
        )
        self.changed.emit()

    def load(self, sensor: Optional[SensorDefinition]) -> None:
        sensor = sensor or SensorDefinition()
        widgets = self.findChildren(QWidget)
        for widget in widgets:
            widget.blockSignals(True)
        self.rectangular_radio.setChecked(sensor.sensor_type == SensorGeometryType.RECTANGULAR)
        self.conical_radio.setChecked(sensor.sensor_type == SensorGeometryType.CONICAL)
        self.cross_fov.setValue(sensor.fov_cross_track_deg)
        self.along_fov.setValue(sensor.fov_along_track_deg)
        self.cone_half_angle.setValue(sensor.cone_half_angle_deg)
        self.conical_resolution.setValue(sensor.conical_resolution)
        self.yaw.setValue(sensor.mount_yaw_deg)
        self.pitch.setValue(sensor.mount_pitch_deg)
        self.roll.setValue(sensor.mount_roll_deg)
        self.offset_x.setValue(sensor.mount_offset_m[0])
        self.offset_y.setValue(sensor.mount_offset_m[1])
        self.offset_z.setValue(sensor.mount_offset_m[2])
        for widget in widgets:
            widget.blockSignals(False)
        self._mode_changed()

    def apply(self, project: Project) -> None:
        project.sensor = SensorDefinition(
            sensor_type=(
                SensorGeometryType.RECTANGULAR
                if self.rectangular_radio.isChecked()
                else SensorGeometryType.CONICAL
            ),
            fov_cross_track_deg=self.cross_fov.value(),
            fov_along_track_deg=self.along_fov.value(),
            cone_half_angle_deg=self.cone_half_angle.value(),
            conical_resolution=self.conical_resolution.value(),
            mount_yaw_deg=self.yaw.value(),
            mount_pitch_deg=self.pitch.value(),
            mount_roll_deg=self.roll.value(),
            mount_offset_m=(self.offset_x.value(), self.offset_y.value(), self.offset_z.value()),
        )

    def set_presentation(self, model: Optional[MissionPresentationModel]) -> None:
        if model is None:
            self.swath_label.setText("Swath: — | Along-track: —")
        else:
            self.swath_label.setText(
                f"Swath: {model.swath_width_str} | Along-track: {model.along_track_length_str}"
            )
