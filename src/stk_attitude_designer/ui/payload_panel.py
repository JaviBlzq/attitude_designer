"""Pointing, settling, jitter, and payload constraint editor."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QVBoxLayout,
    QWidget,
)

from .._compat import compat_zip as zip
from ..adcs.config import AdcsConfig, SettlingMode
from .parameter_help import bind_parameter_help


def _spin(minimum=0.0, maximum=1e9, decimals=4) -> QDoubleSpinBox:
    field = QDoubleSpinBox()
    field.setRange(minimum, maximum)
    field.setDecimals(decimals)
    return field


class PayloadPanel(QWidget):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        settling_box = QGroupBox("Settling")
        settling = QFormLayout(settling_box)
        self.settling_mode = QComboBox()
        self.settling_mode.addItems([mode.value for mode in SettlingMode])
        settling.addRow("Mode", self.settling_mode)
        self.settling_fields = {
            "fixed_time_s": _spin(),
            "rate_threshold_deg_s": _spin(),
            "accel_threshold_deg_s2": _spin(),
            "stable_window_s": _spin(),
        }
        labels = (
            "Fixed time [s]",
            "Rate threshold [deg/s]",
            "Acceleration threshold [deg/s²]",
            "Stable window [s]",
        )
        for label, field in zip(labels, self.settling_fields.values(), strict=True):
            settling.addRow(label, field)
        layout.addWidget(settling_box)

        payload_box = QGroupBox("Payload Usability and Exposure")
        payload = QFormLayout(payload_box)
        self.payload_enabled = QCheckBox("Enable payload constraints")
        payload.addRow(self.payload_enabled)
        names = (
            "max_off_nadir_deg",
            "max_body_rate_deg_s",
            "max_body_accel_deg_s2",
            "max_jitter_arcsec",
            "minimum_stable_duration_s",
            "exposure_time_s",
            "max_rate_during_exposure_deg_s",
            "max_accel_during_exposure_deg_s2",
        )
        labels = (
            "Max off-nadir [deg]",
            "Max body rate [deg/s]",
            "Max body accel [deg/s²]",
            "Max jitter [arcsec]",
            "Minimum stable duration [s]",
            "Exposure time [s]",
            "Exposure max rate [deg/s]",
            "Exposure max accel [deg/s²]",
        )
        self.payload_fields = {name: _spin() for name in names}
        for label, field in zip(labels, self.payload_fields.values(), strict=True):
            payload.addRow(label, field)
        self.require_dwell = QCheckBox("Require dwell before usable")
        payload.addRow(self.require_dwell)
        layout.addWidget(payload_box)

        pointing_box = QGroupBox("Preliminary Pointing Budget [arcsec]")
        pointing = QFormLayout(pointing_box)
        point_names = (
            "star_tracker_arcsec",
            "gyro_arcsec",
            "control_arcsec",
            "alignment_arcsec",
            "thermoelastic_arcsec",
            "jitter_rms_arcsec",
        )
        point_labels = (
            "Star tracker",
            "Gyro",
            "Control",
            "Alignment",
            "Thermoelastic",
            "Jitter RMS",
        )
        self.pointing_fields = {name: _spin() for name in point_names}
        for label, field in zip(point_labels, self.pointing_fields.values(), strict=True):
            pointing.addRow(label, field)
        self.jitter_enabled = QCheckBox("User-defined preliminary jitter proxy")
        pointing.addRow(self.jitter_enabled)
        self.jitter_fields = {
            "base_jitter_arcsec": _spin(),
            "speed_coefficient_arcsec": _spin(),
            "torque_coefficient_arcsec": _spin(),
        }
        for label, field in zip(
            ("Proxy base", "Speed coefficient", "Torque coefficient"),
            self.jitter_fields.values(),
            strict=True,
        ):
            pointing.addRow(label, field)
        layout.addWidget(pointing_box)
        layout.addStretch()
        for widget in self.findChildren(QDoubleSpinBox):
            widget.valueChanged.connect(self.changed)
        for widget in self.findChildren(QComboBox):
            widget.currentIndexChanged.connect(self.changed)
        for widget in self.findChildren(QCheckBox):
            widget.toggled.connect(self.changed)
        self.settling_mode.currentIndexChanged.connect(self._update_dependencies)
        self.payload_enabled.toggled.connect(self._update_dependencies)
        self.jitter_enabled.toggled.connect(self._update_dependencies)
        bind_parameter_help(self.settling_mode, "SE01")
        for field, field_id in zip(self.settling_fields.values(), ("SE02", "SE03", "SE04", "SE05"), strict=True):
            bind_parameter_help(field, field_id)
        bind_parameter_help(self.payload_enabled, "PL01")
        for field, field_id in zip(self.payload_fields.values(), ("PL02", "PL03", "PL04", "PL05", "PL06", "PL07", "PL08", "PL09"), strict=True):
            bind_parameter_help(field, field_id)
        bind_parameter_help(self.require_dwell, "PL10")
        for field, field_id in zip(self.pointing_fields.values(), ("PO01", "PO02", "PO03", "PO04", "PO05", "PO06"), strict=True):
            bind_parameter_help(field, field_id)
        bind_parameter_help(self.jitter_enabled, "JI01")
        for field, field_id in zip(self.jitter_fields.values(), ("JI02", "JI03", "JI04"), strict=True):
            bind_parameter_help(field, field_id)
        self._update_dependencies()

    def _update_dependencies(self, *_):
        threshold_mode = self.settling_mode.currentText() == SettlingMode.THRESHOLD.value
        self.settling_fields["fixed_time_s"].setEnabled(not threshold_mode)
        for name in ("rate_threshold_deg_s", "accel_threshold_deg_s2", "stable_window_s"):
            self.settling_fields[name].setEnabled(threshold_mode)
        payload_enabled = self.payload_enabled.isChecked()
        for field in self.payload_fields.values():
            field.setEnabled(payload_enabled)
        self.require_dwell.setEnabled(payload_enabled)
        for field in self.jitter_fields.values():
            field.setEnabled(self.jitter_enabled.isChecked())

    def load(self, config: AdcsConfig):
        self.blockSignals(True)
        self.settling_mode.setCurrentText(config.settling.mode.value)
        for name, field in self.settling_fields.items():
            field.setValue(getattr(config.settling, name))
        self.payload_enabled.setChecked(config.payload.enabled)
        self.require_dwell.setChecked(config.payload.require_dwell)
        for name, field in self.payload_fields.items():
            field.setValue(getattr(config.payload, name))
        for name, field in self.pointing_fields.items():
            field.setValue(getattr(config.pointing, name))
        self.jitter_enabled.setChecked(config.jitter.enabled)
        for name, field in self.jitter_fields.items():
            field.setValue(getattr(config.jitter, name))
        self.blockSignals(False)
        self._update_dependencies()

    def apply(self, config: AdcsConfig):
        config.settling.mode = SettlingMode(self.settling_mode.currentText())
        for name, field in self.settling_fields.items():
            setattr(config.settling, name, field.value())
        config.payload.enabled = self.payload_enabled.isChecked()
        config.payload.require_dwell = self.require_dwell.isChecked()
        for name, field in self.payload_fields.items():
            setattr(config.payload, name, field.value())
        for name, field in self.pointing_fields.items():
            setattr(config.pointing, name, field.value())
        config.jitter.enabled = self.jitter_enabled.isChecked()
        for name, field in self.jitter_fields.items():
            setattr(config.jitter, name, field.value())
