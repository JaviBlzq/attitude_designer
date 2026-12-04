"""Editable reaction-wheel table and documented configuration presets."""

import typing
from copy import deepcopy
from dataclasses import replace

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..adcs.allocation import wheel_configuration_metrics
from ..adcs.wheel import ReactionWheel
from ..adcs.wheel_config import (
    WheelGeometry,
    import_wheel_models,
    orthogonal_three_wheels,
    pyramid_four_wheels,
    tetrahedral_four_wheels,
)
from . import theme
from .parameter_help import ParameterHelpRegistry, bind_parameter_help, install_table_header_help


class NumericWheelDelegate(QStyledItemDelegate):
    """Locale-aware typed editor for reaction-wheel numeric cells."""

    def createEditor(self, parent, option, index):
        editor = QDoubleSpinBox(parent)
        editor.setRange(-1e12, 1e12)
        editor.setDecimals(9)
        editor.setKeyboardTracking(False)
        return editor

    def setEditorData(self, editor, index):
        raw = index.data(Qt.ItemDataRole.EditRole)
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value, ok = QLocale().toDouble(str(raw))
            value = value if ok else 0.0
        editor.setValue(value)

    def setModelData(self, editor, model, index):
        model.setData(index, editor.value(), Qt.ItemDataRole.EditRole)


class WheelPanel(QWidget):
    changed = Signal()
    HEADERS = (
        "Name",
        "Axis X",
        "Axis Y",
        "Axis Z",
        "Max Torque [N·m]",
        "Max Momentum [N·m·s]",
        "Max Speed [rpm]",
        "Wheel Inertia [kg·m²]",
        "Initial Speed [rpm]",
        "Enabled",
        "Torque Derating",
        "Allocation Weight",
        "Idle Power [W]",
        "Speed Power [W/rpm]",
        "Torque Power [W/N·m]",
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        self.geometry = WheelGeometry.CUSTOM
        self.geometry_label = QLabel("Custom wheel axes (normalized on input)")
        layout.addWidget(self.geometry_label)
        cant_layout = QHBoxLayout()
        cant_layout.addWidget(QLabel("Pyramid cant from +Z:"))
        self.cant_angle = QDoubleSpinBox()
        self.cant_angle.setRange(1, 89)
        self.cant_angle.setDecimals(9)
        self.cant_angle.setValue(54.735610317)
        self.cant_angle.setSuffix(" deg")
        self.cant_angle.setEnabled(False)
        self.cant_angle.valueChanged.connect(self._cant_changed)
        cant_layout.addWidget(self.cant_angle)
        layout.addLayout(cant_layout)
        self.authority_label = QLabel()
        self.authority_label.setWordWrap(True)
        layout.addWidget(self.authority_label)

        # 1. Controllability Status Badge
        self.controllability_banner = QLabel("3-Axis Controllability: Checking...")
        self.controllability_banner.setStyleSheet(
            f"background-color: {theme.VALID_SURFACE}; color: {theme.STATUS_VALID}; padding: 6px 10px; border-radius: 4px; "
            f"font-weight: 600; font-size: 11px; border: 1px solid {theme.VALID_BORDER};"
        )
        layout.addWidget(self.controllability_banner)

        # 2. Reaction Wheel Sizing Helper
        self.sizing_group = QGroupBox("Reaction Wheel Sizing Helper")
        sizing_layout = QVBoxLayout(self.sizing_group)
        sizing_layout.setSpacing(4)

        margin_ctrl_h = QHBoxLayout()
        margin_ctrl_h.addWidget(QLabel("Custom Sizing Margin:"))
        self.custom_margin_spin = QDoubleSpinBox()
        self.custom_margin_spin.setRange(0.0, 300.0)
        self.custom_margin_spin.setValue(30.0)
        self.custom_margin_spin.setSuffix(" %")
        self.custom_margin_spin.setSingleStep(5.0)
        self.custom_margin_spin.valueChanged.connect(self._refresh_sizing_display)
        margin_ctrl_h.addWidget(self.custom_margin_spin)
        margin_ctrl_h.addStretch()
        sizing_layout.addLayout(margin_ctrl_h)

        self.sizing_info = QLabel(
            "Run Preliminary ADCS analysis to compute peak required torque, momentum, and speed sizing."
        )
        self.sizing_info.setStyleSheet(
            f"background-color: {theme.BG_DARK}; color: {theme.TEXT_PRIMARY}; padding: 6px 10px; border-radius: 4px; "
            f"font-family: Consolas, monospace; font-size: 11px; border: 1px solid {theme.SURFACE_1};"
        )
        self.sizing_info.setWordWrap(True)
        sizing_layout.addWidget(self.sizing_info)
        layout.addWidget(self.sizing_group)

        self._last_metrics: typing.Optional[dict] = None

        # 3. Editable Reaction Wheels Table
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        install_table_header_help(
            self.table,
            (
                "RW01",
                "RW02",
                "RW03",
                "RW04",
                "RW05",
                "RW06",
                "RW07",
                "RW08",
                "RW09",
                "RW10",
                "RW11",
                "RW12",
                "RW13",
                "RW14",
                "RW15",
            ),
        )
        delegate = NumericWheelDelegate(self.table)
        for column in (*range(1, 9), *range(10, 15)):
            self.table.setItemDelegateForColumn(column, delegate)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(self._on_table_item_changed)
        layout.addWidget(self.table)

        buttons = QHBoxLayout()
        actions = (
            ("Add Wheel", self.add_wheel),
            ("Duplicate", self.duplicate_wheel),
            ("Delete", self.delete_wheel),
            ("Load 3-Wheel Orthogonal", self.load_orthogonal),
            ("Load 4-Wheel Pyramid", self.load_pyramid),
            ("Load Tetrahedral", self.load_tetrahedral),
            ("Custom", self.select_custom),
            ("Import Wheel Model", self.import_model),
        )
        for label, slot in actions:
            button = QPushButton(label)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        bind_parameter_help(self.custom_margin_spin, "RW18")

    def _on_table_item_changed(self, item=None):
        if item is not None and item.column() in (1, 2, 3):
            self.geometry = WheelGeometry.CUSTOM
            self.cant_angle.setEnabled(False)
            self.geometry_label.setText(self.geometry.value)
        self.update_sizing_data(None)
        self._check_controllability()
        self.changed.emit()

    def _check_controllability(self):
        import numpy as np

        try:
            wheels = self.value()
            metrics = wheel_configuration_metrics(wheels)
            self.configuration_metrics = metrics
            authority = metrics["body_torque_authority_Nm"]
            self.authority_label.setText(
                "Pure body torque authority [N m]: "
                + " | ".join(
                    f"+{axis}/-{axis}: {pair[0]:.5g}/{pair[1]:.5g}"
                    for axis, pair in zip("XYZ", authority)
                )
                + "\nWheel max torque is along its own spin axis; body torque = -A × wheel torque."
            )
            self.authority_label.setToolTip(
                f"Active wheel-axis matrix A: {metrics['wheel_axis_matrix']}"
            )
            enabled = [w for w in wheels if w.enabled]
            if not enabled or len(enabled) < 3:
                self.controllability_banner.setText(
                    f"3-Axis Controllable: NO (Only {len(enabled)} enabled wheel{'s' if len(enabled) != 1 else ''} — minimum 3 required)"
                )
                self.controllability_banner.setStyleSheet(
                    f"background-color: {theme.ERROR_SURFACE}; color: {theme.STATUS_ERROR}; padding: 6px 10px; border-radius: 4px; "
                    f"font-weight: 600; font-size: 11px; border: 1px solid {theme.ERROR_SURFACE};"
                )
                return
            rank = metrics["rank"]
            cond = metrics["condition_number"]
            if rank < 3:
                self.controllability_banner.setText(
                    f"✖ 3-Axis Controllable: NO (Rank {rank}/3 — Wheel axes are linearly dependent!)"
                )
                self.controllability_banner.setStyleSheet(
                    f"background-color: {theme.ERROR_SURFACE}; color: {theme.STATUS_ERROR}; padding: 6px 10px; border-radius: 4px; "
                    f"font-weight: 600; font-size: 11px; border: 1px solid {theme.ERROR_SURFACE};"
                )
            elif cond > 100:
                self.controllability_banner.setText(
                    f"Controllable: YES (Rank 3/3, {len(enabled)} wheels) — Poor Conditioning (Cond: {cond:.1f})"
                )
                self.controllability_banner.setStyleSheet(
                    f"background-color: {theme.WARNING_SURFACE}; color: {theme.STATUS_WARNING}; padding: 6px 10px; border-radius: 4px; "
                    f"font-weight: 600; font-size: 11px; border: 1px solid {theme.WARNING_SURFACE};"
                )
            else:
                self.controllability_banner.setText(
                    f"✔ 3-Axis Controllable: YES (Rank 3/3, {len(enabled)} wheels, Condition: {cond:.2f})"
                )
                self.controllability_banner.setStyleSheet(
                    f"background-color: {theme.VALID_SURFACE}; color: {theme.STATUS_VALID}; padding: 6px 10px; border-radius: 4px; "
                    f"font-weight: 600; font-size: 11px; border: 1px solid {theme.VALID_BORDER};"
                )
        except (TypeError, ValueError, np.linalg.LinAlgError) as exc:
            self.authority_label.setText("Torque authority unavailable: invalid wheel axes")
            self.controllability_banner.setText(f"Invalid wheel configuration: {exc}")
            self.controllability_banner.setStyleSheet(
                f"background-color: {theme.ERROR_SURFACE}; color: {theme.STATUS_ERROR}; padding: 6px 10px; "
                "border-radius: 4px; font-weight: 600; font-size: 11px; "
                f"border: 1px solid {theme.ERROR_SURFACE};"
            )

    def update_sizing_data(self, metrics: typing.Optional[dict]):
        self._last_metrics = metrics
        self._refresh_sizing_display()

    def _refresh_sizing_display(self):
        metrics = self._last_metrics
        if not metrics or "rw_sizing" not in metrics:
            self.sizing_info.setText(
                "Run Preliminary ADCS analysis to compute peak required torque, momentum, and speed sizing."
            )
            return
        s = metrics["rw_sizing"]
        peak_t = float(s.get("peak_torque_Nm", 0.0))
        peak_m = float(s.get("peak_momentum_Nms", 0.0))
        peak_w = float(s.get("peak_speed_rpm", 0.0))
        custom_margin = self.custom_margin_spin.value() / 100.0
        rec_t = peak_t * (1.0 + custom_margin)
        rec_m = peak_m * (1.0 + custom_margin)
        rec_w = peak_w * (1.0 + custom_margin)
        text = (
            f"Peak Required: Torque = {peak_t:.4f} N·m | Momentum = {peak_m:.4f} N·m·s | Speed = {peak_w:.0f} rpm\n"
            f"Recommended (+20% margin): Torque = {peak_t * 1.20:.4f} N·m | Momentum = {peak_m * 1.20:.4f} N·m·s | Speed = {peak_w * 1.20:.0f} rpm\n"
            f"Recommended (+30% margin): Torque = {peak_t * 1.30:.4f} N·m | Momentum = {peak_m * 1.30:.4f} N·m·s | Speed = {peak_w * 1.30:.0f} rpm\n"
            f"Recommended (+{self.custom_margin_spin.value():.0f}% custom): Torque = {rec_t:.4f} N·m | Momentum = {rec_m:.4f} N·m·s | Speed = {rec_w:.0f} rpm"
        )
        self.sizing_info.setText(text)

    @staticmethod
    def _text(value) -> QTableWidgetItem:
        return QTableWidgetItem(str(value))

    def load(self, wheels: list[ReactionWheel], geometry=WheelGeometry.CUSTOM, cant_angle_deg=None):
        self.geometry = WheelGeometry(geometry)
        self.geometry_label.setText(self.geometry.value)
        self.cant_angle.blockSignals(True)
        if cant_angle_deg is not None:
            self.cant_angle.setValue(cant_angle_deg)
        self.cant_angle.setEnabled(self.geometry == WheelGeometry.PYRAMID)
        self.cant_angle.blockSignals(False)
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for wheel in wheels:
            self._append(wheel)
        self.table.blockSignals(False)
        self._check_controllability()

    def _append(self, wheel: ReactionWheel):
        row = self.table.rowCount()
        self.table.insertRow(row)
        values = (
            wheel.name,
            *wheel.axis,
            wheel.max_torque_Nm,
            wheel.max_momentum_Nms,
            wheel.max_speed_rpm,
            wheel.wheel_inertia_kgm2,
            wheel.initial_speed_rpm,
        )
        for column, value in enumerate(values):
            self.table.setItem(row, column, self._text(value))
        enabled = self._text("")
        enabled.setCheckState(Qt.CheckState.Checked if wheel.enabled else Qt.CheckState.Unchecked)
        self.table.setItem(row, 9, enabled)
        for column, value in enumerate(
            (
                wheel.torque_derating_factor,
                wheel.allocation_weight,
                wheel.idle_power_W,
                wheel.speed_power_W_per_rpm,
                wheel.torque_power_W_per_Nm,
            ),
            10,
        ):
            self.table.setItem(row, column, self._text(value))
        for column, field_id in enumerate(
            (
                "RW01",
                "RW02",
                "RW03",
                "RW04",
                "RW05",
                "RW06",
                "RW07",
                "RW08",
                "RW09",
                "RW10",
                "RW11",
                "RW12",
                "RW13",
                "RW14",
                "RW15",
            )
        ):
            item = self.table.item(row, column)
            if item is not None:
                item.setToolTip(ParameterHelpRegistry.get(field_id).short)

    def value(self, previous: typing.Optional[list[ReactionWheel]] = None) -> list[ReactionWheel]:
        old = previous or []
        result = []
        for row in range(self.table.rowCount()):

            def number(column: int, current_row: int = row) -> float:
                item = self.table.item(current_row, column)
                if item is None:
                    return 0.0
                value, ok = QLocale().toDouble(item.text())
                if ok:
                    return value
                return float(item.text().replace(",", "."))

            prior = old[row] if row < len(old) else None
            result.append(
                ReactionWheel(
                    self.table.item(row, 0).text(),
                    [number(1), number(2), number(3)],
                    max_torque_Nm=number(4),
                    max_momentum_Nms=number(5),
                    max_speed_rpm=number(6),
                    wheel_inertia_kgm2=number(7),
                    initial_speed_rpm=number(8),
                    enabled=self.table.item(row, 9).checkState().value == 2,
                    minimum_speed_rpm=prior.minimum_speed_rpm if prior else None,
                    torque_derating_factor=number(10),
                    allocation_weight=number(11),
                    idle_power_W=number(12),
                    speed_power_W_per_rpm=number(13),
                    torque_power_W_per_Nm=number(14),
                )
            )
        return result

    def add_wheel(self):
        self.load([*self.value(), ReactionWheel(f"RW-{self.table.rowCount() + 1}", [1, 0, 0])])
        self.update_sizing_data(None)
        self.changed.emit()

    def duplicate_wheel(self):
        row = self.table.currentRow()
        if row < 0:
            return
        wheels = self.value()
        wheel = deepcopy(wheels[row])
        wheel.name += " Copy"
        self.load([*wheels, wheel])
        self.update_sizing_data(None)
        self.changed.emit()

    def delete_wheel(self):
        row = self.table.currentRow()
        if row >= 0:
            wheels = self.value()
            del wheels[row]
            self.load(wheels)
            self.update_sizing_data(None)
            self.changed.emit()

    def load_orthogonal(self):
        self.load(orthogonal_three_wheels(), WheelGeometry.ORTHOGONAL)
        self.update_sizing_data(None)
        self.changed.emit()

    def load_pyramid(self):
        self.load(pyramid_four_wheels(self.cant_angle.value()), WheelGeometry.PYRAMID)
        self.update_sizing_data(None)
        self.changed.emit()

    def load_tetrahedral(self):
        self.load(tetrahedral_four_wheels(), WheelGeometry.TETRAHEDRAL)
        self.update_sizing_data(None)
        self.changed.emit()

    def select_custom(self):
        self.geometry = WheelGeometry.CUSTOM
        self.geometry_label.setText("Custom: edit normalized axes; add wheels for arbitrary N >= 3")
        self.cant_angle.setEnabled(False)
        self.changed.emit()

    def _cant_changed(self, angle):
        if self.geometry != WheelGeometry.PYRAMID:
            return
        wheels = self.value()
        updated = [
            replace(wheel, axis=axis.axis)
            for wheel, axis in zip(wheels, pyramid_four_wheels(angle))
        ]
        self.load(updated, WheelGeometry.PYRAMID)
        self.update_sizing_data(None)
        self.changed.emit()

    def import_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import wheel model", "", "Wheel Models (*.csv *.json)"
        )
        if not path:
            return
        try:
            wheels = self.value()
            wheels.extend(
                ReactionWheel(axis=[1, 0, 0], **model) for model in import_wheel_models(path)
            )
            self.load(wheels)
            self.update_sizing_data(None)
            self.changed.emit()
        except Exception as exc:  # noqa: BLE001 - GUI file boundary
            QMessageBox.critical(self, "Wheel import failed", str(exc))
