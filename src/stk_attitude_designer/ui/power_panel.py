"""Preliminary power-proxy editor."""

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QFormLayout, QGroupBox, QLabel

from .._compat import compat_zip as zip
from ..adcs.config import PowerProxyConfig
from . import theme
from .analysis_overview import result_field, solution_field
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
        for name, label, maximum in (
            ("solar_panel_area_m2", "Solar Panel Area [m²]", 1e6),
            ("solar_efficiency", "Efficiency [fraction]", 1),
            ("battery_capacity_Wh", "Battery Capacity [Wh]", 1e9),
            ("initial_soc", "Initial SoC [%]", 100),
        ):
            field = QDoubleSpinBox()
            field.setDecimals(4)
            field.setRange(0.0001 if name == "battery_capacity_Wh" else 0, maximum)
            field.valueChanged.connect(self.changed)
            layout.addRow(label, field)
            self.fields[name] = field
        self._available = set(names)
        self.results = {}
        for label in ("Solar Generation [W]", "Net Power [W]", "Min SoC [%]", "Max DoD [%]", "Battery status"):
            value = QLabel("—")
            value.setStyleSheet("font-family: Consolas, monospace;")
            layout.addRow(label, value)
            self.results[label] = value
        self._update_dependencies()

    def set_solution(self, solution):
        power = solution_field(solution, "power_soc")
        for label, key, scale in (
            ("Solar Generation [W]", "solar_generation_W", 1),
            ("Net Power [W]", "net_bus_power_W", 1),
            ("Min SoC [%]", "minimum_soc", 100),
            ("Max DoD [%]", "depth_of_discharge", 100),
        ):
            data = result_field(power, key)
            value = np.asarray(data, dtype=float) if data is not None else np.array([])
            self.results[label].setText(f"{scale * value.mean():.2f}" if value.size else "—")
            if value.size > 1:
                self.results[label].setToolTip("Mean over available samples")
            else:
                self.results[label].setToolTip("")
        low = result_field(power, "BATTERY_SOC_LOW")
        status = self.results["Battery status"]
        status.setText("—" if low is None else "BATTERY_SOC_LOW" if low else "OK")
        color = theme.STATUS_WARNING if low else theme.TEXT_SECONDARY
        status.setStyleSheet(f"font-family: Consolas, monospace; color:{color};")

    def _update_dependencies(self, *_):
        for name, field in self.fields.items():
            field.setEnabled(self.enabled.isChecked() and name in self._available)

    def load(self, config: PowerProxyConfig, extended=None):
        self.blockSignals(True)
        self.enabled.setChecked(config.enabled)
        self._available = {name for name in self.fields if hasattr(config, name) or hasattr(extended, name)}
        for name, field in self.fields.items():
            scale = 100 if name == "initial_soc" else 1
            field.setValue(scale * (getattr(config, name, getattr(extended, name, 0)) or 0))
        self.blockSignals(False)
        self._update_dependencies()

    def apply(self, config: PowerProxyConfig, extended=None):
        config.enabled = self.enabled.isChecked()
        for name, field in self.fields.items():
            target = config if hasattr(config, name) else extended
            if hasattr(target, name):
                value = field.value() / (100 if name == "initial_soc" else 1)
                setattr(target, name, value)
