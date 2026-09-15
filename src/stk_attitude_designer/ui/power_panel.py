"""Preliminary power-proxy editor."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox

from .._compat import compat_zip as zip
from ..adcs.config import PowerProxyConfig
from .parameter_help import bind_parameter_help


class PowerPanel(QGroupBox):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__("Preliminary Power Proxy", parent)
        layout = QFormLayout(self)
        self.enabled = QCheckBox("Enable power proxy")
        layout.addRow(self.enabled)
        names = (
            "base_spacecraft_power_W",
            "payload_off_power_W",
            "payload_standby_power_W",
            "payload_imaging_power_W",
        )
        labels = (
            "Base spacecraft [W]",
            "Payload off [W]",
            "Payload standby [W]",
            "Payload imaging [W]",
        )
        self.fields = {}
        for name, label in zip(names, labels, strict=True):
            field = QDoubleSpinBox()
            field.setRange(0, 1e9)
            field.setDecimals(3)
            field.valueChanged.connect(self.changed)
            layout.addRow(label, field)
            self.fields[name] = field
        self.enabled.toggled.connect(self.changed)
        self.enabled.toggled.connect(self._update_dependencies)
        bind_parameter_help(self.enabled, "PW01")
        for field, field_id in zip(self.fields.values(), ("PW02", "PW03", "PW04", "PW05"), strict=True):
            bind_parameter_help(field, field_id)
        self._update_dependencies()

    def _update_dependencies(self, *_):
        for field in self.fields.values():
            field.setEnabled(self.enabled.isChecked())

    def load(self, config: PowerProxyConfig):
        self.blockSignals(True)
        self.enabled.setChecked(config.enabled)
        for name, field in self.fields.items():
            field.setValue(getattr(config, name))
        self.blockSignals(False)
        self._update_dependencies()

    def apply(self, config: PowerProxyConfig):
        config.enabled = self.enabled.isChecked()
        for name, field in self.fields.items():
            setattr(config, name, field.value())
