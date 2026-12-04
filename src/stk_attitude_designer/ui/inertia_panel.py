"""Spacecraft mass, geometry, and inertia editor supporting Mode A (Manual) and Mode B (Estimate From Geometry)."""

from __future__ import annotations

import typing

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .._compat import compat_zip as zip
from ..adcs.inertia import (
    InertiaMode,
    SpacecraftGeometry,
    SpacecraftInertia,
    estimate_inertia_from_geometry,
)
from . import theme
from .parameter_help import bind_parameter_help


class InertiaPanel(QGroupBox):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__("Spacecraft Mass & Inertia Properties", parent)
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(8)

        # 1. Mass & Mode Header
        top_form = QFormLayout()
        self.mass_spin = QDoubleSpinBox()
        self.mass_spin.setRange(0.1, 100000.0)
        self.mass_spin.setValue(100.0)
        self.mass_spin.setDecimals(1)
        self.mass_spin.setSuffix(" kg")
        self.mass_spin.valueChanged.connect(self._on_geometry_changed)
        top_form.addRow("Spacecraft Mass:", self.mass_spin)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Mode A: Manual Inertia Matrix", InertiaMode.MANUAL)
        self.mode_combo.addItem("Mode B: Estimate From Geometry", InertiaMode.GEOMETRY)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        top_form.addRow("Inertia Mode:", self.mode_combo)
        main_layout.addLayout(top_form)

        # 2. Mode B: Geometry Estimation Group
        self.geom_group = QGroupBox("Mode B: Spacecraft Geometry (Bus & Deployables)")
        geom_layout = QVBoxLayout(self.geom_group)

        geom_form = QFormLayout()
        # Bus dimensions Lx, Ly, Lz
        bus_box = QWidget()
        bus_h = QHBoxLayout(bus_box)
        bus_h.setContentsMargins(0, 0, 0, 0)
        self.bus_x = QDoubleSpinBox()
        self.bus_x.setRange(0.05, 50.0)
        self.bus_x.setValue(0.8)
        self.bus_x.setPrefix("Lx: ")
        self.bus_x.setSuffix(" m")
        self.bus_y = QDoubleSpinBox()
        self.bus_y.setRange(0.05, 50.0)
        self.bus_y.setValue(0.6)
        self.bus_y.setPrefix("Ly: ")
        self.bus_y.setSuffix(" m")
        self.bus_z = QDoubleSpinBox()
        self.bus_z.setRange(0.05, 50.0)
        self.bus_z.setValue(0.7)
        self.bus_z.setPrefix("Lz: ")
        self.bus_z.setSuffix(" m")
        for spin in (self.bus_x, self.bus_y, self.bus_z):
            spin.setDecimals(3)
            spin.valueChanged.connect(self._on_geometry_changed)
            bus_h.addWidget(spin)
        geom_form.addRow("Bus Dimensions:", bus_box)

        # Solar Wings
        sa_box = QWidget()
        sa_h = QHBoxLayout(sa_box)
        sa_h.setContentsMargins(0, 0, 0, 0)
        self.sa_len = QDoubleSpinBox()
        self.sa_len.setRange(0.05, 50.0)
        self.sa_len.setValue(0.8)
        self.sa_len.setPrefix("Length: ")
        self.sa_len.setSuffix(" m")
        self.sa_width = QDoubleSpinBox()
        self.sa_width.setRange(0.05, 20.0)
        self.sa_width.setValue(0.4)
        self.sa_width.setPrefix("Width: ")
        self.sa_width.setSuffix(" m")
        self.sa_fraction = QDoubleSpinBox()
        self.sa_fraction.setRange(0.0, 0.5)
        self.sa_fraction.setValue(0.12)
        self.sa_fraction.setSingleStep(0.01)
        self.sa_fraction.setPrefix("Mass: ")
        self.sa_fraction.setSuffix(" frac")
        self.sa_thickness = QDoubleSpinBox()
        self.sa_thickness.setRange(0.0001, 5.0)
        self.sa_thickness.setValue(0.02)
        self.sa_thickness.setPrefix("Thickness: ")
        self.sa_thickness.setSuffix(" m")
        for spin in (self.sa_len, self.sa_width, self.sa_thickness, self.sa_fraction):
            spin.setDecimals(3)
            spin.valueChanged.connect(self._on_geometry_changed)
            sa_h.addWidget(spin)
        geom_form.addRow("Solar Wings (±Y):", sa_box)

        # Payload
        pl_box = QWidget()
        pl_h = QHBoxLayout(pl_box)
        pl_h.setContentsMargins(0, 0, 0, 0)
        self.pl_diam = QDoubleSpinBox()
        self.pl_diam.setRange(0.02, 5.0)
        self.pl_diam.setValue(0.25)
        self.pl_diam.setPrefix("Diam: ")
        self.pl_diam.setSuffix(" m")
        self.pl_len = QDoubleSpinBox()
        self.pl_len.setRange(0.02, 10.0)
        self.pl_len.setValue(0.35)
        self.pl_len.setPrefix("Baffle: ")
        self.pl_len.setSuffix(" m")
        for spin in (self.pl_diam, self.pl_len):
            spin.setDecimals(3)
            spin.valueChanged.connect(self._on_geometry_changed)
            pl_h.addWidget(spin)
        geom_form.addRow("Payload Aperture:", pl_box)
        self.payload_axis = QComboBox()
        self.payload_axis.addItems(["+Z", "-Z", "+X", "-X", "+Y", "-Y"])
        self.payload_axis.currentIndexChanged.connect(self._on_geometry_changed)
        geom_form.addRow("Payload geometry axis:", self.payload_axis)
        geom_layout.addLayout(geom_form)

        # Live estimated readout banner
        self.lbl_estimated = QLabel(
            "Estimated: Ixx = 18.00 kg·m² | Iyy = 15.00 kg·m² | Izz = 12.00 kg·m²"
        )
        self.lbl_estimated.setStyleSheet(
            f"background-color: {theme.SURFACE_1}; color: {theme.ACCENT_LIGHT}; padding: 5px 8px; border-radius: 4px; "
            "font-family: Consolas, monospace; font-size: 11px; font-weight: 600;"
        )
        geom_layout.addWidget(self.lbl_estimated)

        btn_copy = QPushButton("Copy Estimated to Manual Inertia")
        btn_copy.setToolTip(
            "Copy the calculated geometry inertia values into the Mode A manual fields"
        )
        btn_copy.clicked.connect(self.copy_estimated_to_manual)
        geom_layout.addWidget(btn_copy)

        main_layout.addWidget(self.geom_group)

        # 3. Mode A: Manual Inertia Group
        self.manual_group = QGroupBox("Mode A: Manual Inertia Matrix [kg·m²]")
        manual_layout = QFormLayout(self.manual_group)

        self.fields: dict[str, QDoubleSpinBox] = {}
        labels = {
            "ixx_kgm2": "Ixx",
            "iyy_kgm2": "Iyy",
            "izz_kgm2": "Izz",
            "ixy_kgm2": "Ixy",
            "ixz_kgm2": "Ixz",
            "iyz_kgm2": "Iyz",
        }
        for index, (name, label) in enumerate(labels.items()):
            field = QDoubleSpinBox()
            field.setRange(-1e9 if index >= 3 else 1e-9, 1e9)
            field.setDecimals(6)
            field.valueChanged.connect(self.changed)
            manual_layout.addRow(label, field)
            self.fields[name] = field
            if index >= 3:
                field.setVisible(False)
                manual_layout.labelForField(field).setVisible(False)

        self.advanced = QCheckBox("Advanced off-diagonal products of inertia")
        self.advanced.toggled.connect(self._advanced_toggled)
        self.advanced.toggled.connect(self.changed)
        manual_layout.addRow(self.advanced)

        main_layout.addWidget(self.manual_group)
        self._update_estimated_display()
        for widget, field_id in (
            (self.mass_spin, "IN01"),
            (self.mode_combo, "IN02"),
            (self.bus_x, "IN03"),
            (self.bus_y, "IN04"),
            (self.bus_z, "IN05"),
            (self.sa_len, "IN06"),
            (self.sa_width, "IN07"),
            (self.sa_thickness, "IN08"),
            (self.sa_fraction, "IN09"),
            (self.pl_diam, "IN10"),
            (self.pl_len, "IN11"),
            (self.payload_axis, "IN12"),
            (self.advanced, "IN21"),
        ):
            bind_parameter_help(widget, field_id)
        for name, field_id in zip(
            self.fields, ("IN13", "IN14", "IN15", "IN16", "IN17", "IN18"), strict=True
        ):
            bind_parameter_help(self.fields[name], field_id)

    def _advanced_toggled(self, checked: bool):
        layout = self.manual_group.layout()
        for name in ("ixy_kgm2", "ixz_kgm2", "iyz_kgm2"):
            field = self.fields[name]
            field.setVisible(checked)
            layout.labelForField(field).setVisible(checked)

    def _on_mode_changed(self):
        mode = self.mode_combo.currentData()
        is_geom = mode == InertiaMode.GEOMETRY
        self.manual_group.setEnabled(not is_geom)
        self.lbl_estimated.setText(self.lbl_estimated.text().replace("Inactive estimate — ", ""))
        if not is_geom:
            self.lbl_estimated.setText("Inactive estimate — " + self.lbl_estimated.text())
        self.changed.emit()

    def _on_geometry_changed(self):
        self._update_estimated_display()
        self.changed.emit()

    def _update_estimated_display(self):
        geom = self.geometry()
        est = estimate_inertia_from_geometry(geom)
        self.lbl_estimated.setText(
            f"Estimated: Ixx = {est.ixx_kgm2:.3f} kg·m² | Iyy = {est.iyy_kgm2:.3f} kg·m² | Izz = {est.izz_kgm2:.3f} kg·m²"
        )
        if self.mode_combo.currentData() != InertiaMode.GEOMETRY:
            self.lbl_estimated.setText("Inactive estimate — " + self.lbl_estimated.text())

    def copy_estimated_to_manual(self):
        geom = self.geometry()
        est = estimate_inertia_from_geometry(geom)
        self.fields["ixx_kgm2"].setValue(est.ixx_kgm2)
        self.fields["iyy_kgm2"].setValue(est.iyy_kgm2)
        self.fields["izz_kgm2"].setValue(est.izz_kgm2)
        self.fields["ixy_kgm2"].setValue(0.0)
        self.fields["ixz_kgm2"].setValue(0.0)
        self.fields["iyz_kgm2"].setValue(0.0)
        self.changed.emit()

    def geometry(self) -> SpacecraftGeometry:
        return SpacecraftGeometry(
            mass_kg=self.mass_spin.value(),
            bus_x_m=self.bus_x.value(),
            bus_y_m=self.bus_y.value(),
            bus_z_m=self.bus_z.value(),
            solar_array_length_m=self.sa_len.value(),
            solar_array_width_m=self.sa_width.value(),
            solar_array_thickness_m=self.sa_thickness.value(),
            solar_array_mass_fraction=self.sa_fraction.value(),
            payload_aperture_diameter_m=self.pl_diam.value(),
            payload_baffle_length_m=self.pl_len.value(),
            payload_boresight_axis=self.payload_axis.currentText(),
        )

    def load(
        self,
        inertia: SpacecraftInertia,
        advanced: bool = False,
        mass_kg: float = 100.0,
        mode: InertiaMode = InertiaMode.MANUAL,
        geometry: typing.Optional[SpacecraftGeometry] = None,
    ):
        self.blockSignals(True)
        self.mass_spin.setValue(float(mass_kg))
        idx = self.mode_combo.findData(mode)
        if idx >= 0:
            self.mode_combo.setCurrentIndex(idx)
        if geometry is not None:
            self.bus_x.setValue(geometry.bus_x_m)
            self.bus_y.setValue(geometry.bus_y_m)
            self.bus_z.setValue(geometry.bus_z_m)
            self.sa_len.setValue(geometry.solar_array_length_m)
            self.sa_width.setValue(geometry.solar_array_width_m)
            self.sa_thickness.setValue(geometry.solar_array_thickness_m)
            self.sa_fraction.setValue(geometry.solar_array_mass_fraction)
            self.pl_diam.setValue(geometry.payload_aperture_diameter_m)
            self.pl_len.setValue(geometry.payload_baffle_length_m)
            self.payload_axis.setCurrentText(geometry.payload_boresight_axis)
        self.advanced.setChecked(advanced)
        self._advanced_toggled(advanced)
        for name, field in self.fields.items():
            field.setValue(float(getattr(inertia, name)))
        self._on_mode_changed()
        self._update_estimated_display()
        self.blockSignals(False)

    def manual_inertia(self) -> SpacecraftInertia:
        return SpacecraftInertia(**{name: field.value() for name, field in self.fields.items()})

    def value(self) -> SpacecraftInertia:
        """Return effective inertia: estimated from geometry if in Mode B, else manual tensor."""
        if self.mode_combo.currentData() == InertiaMode.GEOMETRY:
            return estimate_inertia_from_geometry(self.geometry())
        return self.manual_inertia()
