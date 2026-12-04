"""Orbit configuration editor for the v4 mission pipeline."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
    TLEOrbitDefinition,
)
from ..domain.project import Project
from ..geometry.wgs84 import WGS84_A
from . import theme
from .parameter_help import bind_parameter_help


@dataclass(frozen=True)
class OrbitPreset:
    semi_major_axis_km: float
    eccentricity: float
    inclination_deg: float
    raan_deg: float = 0.0
    arg_perigee_deg: float = 0.0
    mean_anomaly_deg: float = 0.0


ORBIT_PRESETS = {
    "SSO 561 km (10:30 LTDN)": OrbitPreset(6378.137 + 561.0, 0.0001, 97.6, 120.0),
    "SSO 705 km": OrbitPreset(6378.137 + 705.0, 0.0001, 98.2, 120.0),
    "ISS Orbit (410 km, 51.6°)": OrbitPreset(6378.137 + 410.0, 0.0004, 51.6),
    "Starlink 550 km": OrbitPreset(6378.137 + 550.0, 0.0001, 53.0),
    "Molniya 63.4°": OrbitPreset(26600.0, 0.74, 63.4, 0.0, 270.0),
    "GEO 35786 km": OrbitPreset(42164.137, 0.0, 0.0),
}


def _tle_checksum(line: str) -> int:
    return sum(int(char) if char.isdigit() else 1 if char == "-" else 0 for char in line[:68]) % 10


def validate_tle_lines(line1: str, line2: str) -> tuple[bool, str]:
    """Validate fixed width, line numbers, catalog identity, and NORAD checksums."""
    for index, line in enumerate((line1, line2), 1):
        if len(line) != 69:
            return False, f"Line {index} must contain exactly 69 characters"
        if not line.startswith(f"{index} "):
            return False, f"Line {index} identifier is invalid"
        if not line[-1].isdigit() or _tle_checksum(line) != int(line[-1]):
            return False, f"Line {index} checksum mismatch"
    if line1[2:7] != line2[2:7]:
        return False, "TLE catalog IDs do not match"
    return True, "Valid TLE"


class OrbitPanel(QGroupBox):
    changed = Signal()
    valid_changed = Signal(bool)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__("Orbit Source", parent)
        self.setObjectName("orbitConfigurationPage")
        root = QVBoxLayout(self)
        source = QHBoxLayout()
        self.tle_radio = QRadioButton("TLE / SGP4")
        self.keplerian_radio = QRadioButton("Keplerian Elements")
        self.source_group = QButtonGroup(self)
        self.source_group.addButton(self.tle_radio)
        self.source_group.addButton(self.keplerian_radio)
        source.addWidget(self.tle_radio)
        source.addWidget(self.keplerian_radio)
        root.addLayout(source)
        propagator_row = QFormLayout()
        self.propagator = QComboBox()
        propagator_row.addRow("Propagator", self.propagator)
        root.addLayout(propagator_row)
        self.propagator.currentIndexChanged.connect(self._edited)

        self.preset = QComboBox()
        self.preset.addItems(list(ORBIT_PRESETS))
        root.addWidget(self.preset)

        self.tle_form = QWidget()
        tle_layout = QFormLayout(self.tle_form)
        self.satellite_name = QLineEdit("TLE satellite")
        self.tle_line1 = QLineEdit()
        self.tle_line2 = QLineEdit()
        self.tle_line1.setObjectName("tleLine1")
        self.tle_line2.setObjectName("tleLine2")
        self.tle_line1.setPlaceholderText("1 NNNNNU ...")
        self.tle_line2.setPlaceholderText("2 NNNNN ...")
        self.tle_status = QLabel("Enter two TLE lines")
        tle_layout.addRow("Satellite", self.satellite_name)
        tle_layout.addRow("TLE Line 1", self.tle_line1)
        tle_layout.addRow("TLE Line 2", self.tle_line2)
        actions = QHBoxLayout()
        self.validate_tle_button = QPushButton("Validate TLE")
        self.validate_tle_button.setObjectName("validateTleButton")
        self.load_tle_button = QPushButton("Load from file…")
        actions.addWidget(self.validate_tle_button)
        actions.addWidget(self.load_tle_button)
        actions.addStretch()
        tle_layout.addRow(actions)
        tle_layout.addRow(self.tle_status)
        metadata = QGroupBox("Parsed TLE data")
        metadata_layout = QGridLayout(metadata)
        self.tle_metadata: dict[str, QLabel] = {}
        for row, (key, label) in enumerate(
            (
                ("norad", "NORAD ID"),
                ("epoch", "Epoch"),
                ("inclination", "Inclination"),
                ("eccentricity", "Eccentricity"),
                ("raan", "RAAN"),
                ("arg_perigee", "Argument of Perigee"),
                ("mean_motion", "Mean Motion"),
            )
        ):
            name = QLabel(label)
            name.setStyleSheet(f"color:{theme.TEXT_SECONDARY};")
            value = QLabel("—")
            metadata_layout.addWidget(name, row, 0)
            metadata_layout.addWidget(value, row, 1)
            self.tle_metadata[key] = value
        tle_layout.addRow(metadata)
        self.tle_readout = QLabel()
        self.tle_readout.setVisible(False)
        root.addWidget(self.tle_form)

        self.keplerian_form = QWidget()
        kep_layout = QFormLayout(self.keplerian_form)
        self.epoch = QLineEdit("2026-01-01T00:00:00Z")
        self.semi_major_axis = self._spin(0.0, 500000.0, 6939.137, 3, " km")
        self.eccentricity = self._spin(-1.0, 2.0, 0.0001, 6)
        self.inclination = self._spin(-360.0, 360.0, 97.6, 4, "°")
        self.raan = self._spin(-360.0, 360.0, 120.0, 4, "°")
        self.arg_perigee = self._spin(-360.0, 360.0, 0.0, 4, "°")
        self.mean_anomaly = self._spin(-360.0, 360.0, 0.0, 4, "°")
        for label, widget in (
            ("Epoch UTC", self.epoch),
            ("Semi-major axis", self.semi_major_axis),
            ("Eccentricity", self.eccentricity),
            ("Inclination", self.inclination),
            ("RAAN", self.raan),
            ("Argument of perigee", self.arg_perigee),
            ("Mean anomaly", self.mean_anomaly),
        ):
            kep_layout.addRow(label, widget)
        root.addWidget(self.keplerian_form)

        bind_parameter_help(self.tle_radio, "ORB01")
        bind_parameter_help(self.tle_line1, "ORB02")
        bind_parameter_help(self.tle_line2, "ORB03")
        bind_parameter_help(self.semi_major_axis, "ORB04")
        bind_parameter_help(self.eccentricity, "ORB05")
        bind_parameter_help(self.inclination, "ORB06")
        bind_parameter_help(self.raan, "ORB07")
        bind_parameter_help(self.arg_perigee, "ORB08")

        self.tle_radio.toggled.connect(self._source_changed)
        self.validate_tle_button.clicked.connect(self._validate_tle_action)
        self.load_tle_button.clicked.connect(self._load_tle_file)
        self.preset.currentTextChanged.connect(self._preset_selected)
        for edit in (self.satellite_name, self.tle_line1, self.tle_line2, self.epoch):
            edit.textChanged.connect(self._edited)
        for spin in (
            self.semi_major_axis,
            self.eccentricity,
            self.inclination,
            self.raan,
            self.arg_perigee,
            self.mean_anomaly,
        ):
            spin.valueChanged.connect(self._edited)
        self.keplerian_radio.setChecked(True)
        self._source_changed()

    @staticmethod
    def _spin(low: float, high: float, value: float, decimals: int, suffix: str = ""):
        widget = QDoubleSpinBox()
        widget.setRange(low, high)
        widget.setDecimals(decimals)
        widget.setValue(value)
        widget.setSuffix(suffix)
        return widget

    def _source_changed(self, *_):
        tle = self.tle_radio.isChecked()
        options = (("SGP4", "sgp4"),) if tle else (
            ("Keplerian", "keplerian"),
            ("J2 Secular", "j2_secular"),
            ("J2 Numerical", "j2_numerical"),
        )
        previous = self.propagator.currentData()
        self.propagator.blockSignals(True)
        self.propagator.clear()
        for label, value in options:
            self.propagator.addItem(label, value)
        self.propagator.setCurrentIndex(max(0, self.propagator.findData(previous)))
        self.propagator.blockSignals(False)
        self.tle_form.setVisible(tle)
        self.keplerian_form.setVisible(not tle)
        self._edited()

    def _edited(self, *_):
        valid, message = self.validate()
        self.tle_status.setText(message if self.tle_radio.isChecked() else "Keplerian inputs valid")
        self.tle_status.setStyleSheet(f"color:{theme.TEXT_SECONDARY if valid else theme.STATUS_ERROR};")
        self.valid_changed.emit(valid)
        self.changed.emit()

    def _validate_tle_action(self) -> None:
        valid, message = self.validate()
        self.tle_status.setText(message)
        self.tle_status.setStyleSheet(f"color:{theme.TEXT_SECONDARY if valid else theme.STATUS_ERROR};")

    def _load_tle_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load two-line element set", "", "TLE (*.tle *.txt);;All files (*)"
        )
        if not path:
            return
        lines = [
            line.strip()
            for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if len(lines) >= 3 and not lines[0].startswith("1 "):
            self.satellite_name.setText(lines[0])
            lines = lines[1:]
        if len(lines) < 2:
            self.tle_status.setText("File must contain TLE line 1 and line 2")
            self.tle_status.setStyleSheet(f"color:{theme.STATUS_ERROR};")
            return
        self.tle_line1.setText(lines[0])
        self.tle_line2.setText(lines[1])
        self._validate_tle_action()

    def _preset_selected(self, name: str):
        preset = ORBIT_PRESETS.get(name)
        if preset is None:
            return
        self.keplerian_radio.setChecked(True)
        for widget, value in (
            (self.semi_major_axis, preset.semi_major_axis_km),
            (self.eccentricity, preset.eccentricity),
            (self.inclination, preset.inclination_deg),
            (self.raan, preset.raan_deg),
            (self.arg_perigee, preset.arg_perigee_deg),
            (self.mean_anomaly, preset.mean_anomaly_deg),
        ):
            widget.setValue(value)

    def validate(self) -> tuple[bool, str]:
        if self.tle_radio.isChecked():
            valid, message = validate_tle_lines(self.tle_line1.text(), self.tle_line2.text())
            if valid:
                line1, line2 = self.tle_line1.text(), self.tle_line2.text()
                values = {
                    "norad": line1[2:7].strip(),
                    "epoch": line1[18:32].strip(),
                    "inclination": f"{line2[8:16].strip()}°",
                    "eccentricity": f"0.{line2[26:33].strip()}",
                    "raan": f"{line2[17:25].strip()}°",
                    "arg_perigee": f"{line2[34:42].strip()}°",
                    "mean_motion": f"{line2[52:63].strip()} rev/day",
                }
                for key, value in values.items():
                    self.tle_metadata[key].setText(value)
                self.tle_readout.setText(
                    " | ".join(f"{key}: {value}" for key, value in values.items())
                )
            else:
                for value in self.tle_metadata.values():
                    value.setText("—")
            return valid, message
        if self.semi_major_axis.value() <= WGS84_A / 1000.0:
            return False, "Semi-major axis must exceed 6378.137 km"
        if not 0.0 <= self.eccentricity.value() < 1.0:
            return False, "Eccentricity must be elliptic [0, 1)"
        if not 0.0 <= self.inclination.value() <= 180.0:
            return False, "Inclination must lie in [0, 180] degrees"
        return True, "Valid Keplerian orbit"

    def load(self, definition: Optional[OrbitDefinition]) -> None:
        blockers = [self, self.preset]
        for item in blockers:
            item.blockSignals(True)
        if definition is None:
            definition = OrbitDefinition(
                OrbitType.KEPLERIAN,
                datetime(2026, 1, 1, tzinfo=timezone.utc),
                keplerian=KeplerianOrbitDefinition(),
            )
        self.epoch.setText(definition.epoch_utc.isoformat().replace("+00:00", "Z"))
        if definition.orbit_type == OrbitType.TLE and definition.tle is not None:
            self.tle_radio.setChecked(True)
            self.satellite_name.setText(definition.tle.name)
            self.tle_line1.setText(definition.tle.line1)
            self.tle_line2.setText(definition.tle.line2)
        elif definition.keplerian is not None:
            self.keplerian_radio.setChecked(True)
            element = definition.keplerian
            self.semi_major_axis.setValue(element.semi_major_axis_m / 1000.0)
            self.eccentricity.setValue(element.eccentricity)
            self.inclination.setValue(element.inclination_deg)
            self.raan.setValue(element.raan_deg)
            self.arg_perigee.setValue(element.arg_perigee_deg)
            self.mean_anomaly.setValue(element.mean_anomaly_deg)
        self._source_changed()
        value = getattr(definition, "propagator_type", definition.orbit_type)
        self.propagator.setCurrentIndex(max(0, self.propagator.findData(getattr(value, "value", value))))
        self.propagator.setEnabled(hasattr(definition, "propagator_type") or hasattr(OrbitType, "J2_SECULAR"))
        for item in blockers:
            item.blockSignals(False)

    def apply(self, project: Project) -> None:
        valid, message = self.validate()
        if not valid:
            raise ValueError(message)
        epoch = datetime.fromisoformat(self.epoch.text().strip().replace("Z", "+00:00"))
        if epoch.tzinfo is None:
            raise ValueError("Orbit epoch must include a UTC offset")
        epoch = epoch.astimezone(timezone.utc)
        if self.tle_radio.isChecked():
            project.orbit = OrbitDefinition(
                OrbitType.TLE,
                epoch,
                tle=TLEOrbitDefinition(
                    self.tle_line1.text(), self.tle_line2.text(), self.satellite_name.text()
                ),
            )
        else:
            orbit_type = OrbitType.KEPLERIAN
            if hasattr(OrbitType, "J2_SECULAR") and not hasattr(OrbitDefinition, "propagator_type"):
                orbit_type = OrbitType(self.propagator.currentData())
            project.orbit = OrbitDefinition(
                orbit_type,
                epoch,
                keplerian=KeplerianOrbitDefinition(
                    self.semi_major_axis.value() * 1000.0,
                    self.eccentricity.value(),
                    self.inclination.value(),
                    self.raan.value(),
                    self.arg_perigee.value(),
                    self.mean_anomaly.value(),
                ),
            )
        if hasattr(project.orbit, "propagator_type"):
            value = self.propagator.currentData()
            previous = project.orbit.propagator_type
            if hasattr(previous, "value"):
                value = type(previous)(value)
            project.orbit = replace(project.orbit, propagator_type=value)
