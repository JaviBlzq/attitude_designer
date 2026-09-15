"""Maneuver list manager with quick presets and maneuver creation actions."""

from __future__ import annotations

from copy import deepcopy
import typing
from uuid import uuid4

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.maneuvers import (
    Axis,
    CustomManeuver,
    DefineBy,
    HoldManeuver,
    InitialPosition,
    Maneuver,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
)
from ..domain.presets import PRESETS
from .theme import COLOR_PITCH, COLOR_ROLL, COLOR_YAW


class ManeuverList(QWidget):
    selection_changed = Signal(object)
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.maneuvers: list[Maneuver] = []
        self._loading = False
        self.sequential = False
        self.scenario_duration = 120.0
        self.resolved_segments = ()

        self.list = QListWidget()
        self.list.currentItemChanged.connect(self._selected)
        self.list.itemChanged.connect(self._item_changed)

        self.btn_add = QPushButton("+ Add Segment")
        self.btn_presets = QPushButton("Insert Template ▼")
        self.btn_duplicate = QPushButton("Duplicate after")
        self.btn_delete = QPushButton("Delete")
        self.btn_up = QPushButton("Move up")
        self.btn_down = QPushButton("Move down")

        self.btn_add.clicked.connect(self._show_add_menu)
        self.btn_presets.clicked.connect(self._show_presets_menu)
        self.btn_duplicate.clicked.connect(self._duplicate)
        self.btn_delete.clicked.connect(self._delete)
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down.clicked.connect(lambda: self._move(1))

        btn_row_1 = QHBoxLayout()
        btn_row_1.addWidget(self.btn_add, 1)
        btn_row_1.addWidget(self.btn_presets, 1)

        btn_row_2 = QHBoxLayout()
        btn_row_2.addWidget(self.btn_duplicate)
        btn_row_2.addWidget(self.btn_delete)
        btn_row_2.addWidget(self.btn_up)
        btn_row_2.addWidget(self.btn_down)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)
        layout.addWidget(self.list)
        layout.addLayout(btn_row_1)
        layout.addLayout(btn_row_2)

    def load(
        self,
        maneuvers: list[Maneuver],
        sequential: typing.Optional[bool] = None,
        scenario_duration: typing.Optional[float] = None,
    ) -> None:
        self._loading = True
        self.maneuvers = maneuvers
        if sequential is not None:
            self.sequential = sequential
        if scenario_duration is not None:
            self.scenario_duration = scenario_duration
        self.list.clear()

        for m in maneuvers:
            label = self._format_item_label(m)
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, m.id)
            item.setFlags(
                item.flags() | Qt.ItemFlag.ItemIsEditable | Qt.ItemFlag.ItemIsUserCheckable
            )
            item.setCheckState(Qt.CheckState.Checked if m.enabled else Qt.CheckState.Unchecked)

            # Axis color hint
            if isinstance(m, ScanManeuver):
                col = (
                    COLOR_ROLL
                    if m.axis == Axis.ROLL
                    else (COLOR_PITCH if m.axis == Axis.PITCH else COLOR_YAW)
                )
                item.setForeground(QColor(col))
            self.list.addItem(item)

        self._loading = False
        if self.list.count():
            self.list.setCurrentRow(0)

    def _format_item_label(self, m: Maneuver) -> str:
        end = m.start_time_s + self._duration(m)
        time_text = f"{m.start_time_s:g}–{min(end, self.scenario_duration):g}s"
        if isinstance(m, ScanManeuver):
            return f"[{m.axis.value[0]} · {time_text}] {m.name}"
        if isinstance(m, SlewManeuver):
            axes = "".join(a[0] for a in m.axes)
            return f"[{axes} · {time_text}] {m.name}"
        if isinstance(m, HoldManeuver):
            axes = "".join(axis[0] for axis in m.axes)
            return f"[H:{axes} · {time_text}] {m.name}"
        return f"[CSV · {time_text}] {m.name}"

    def _duration(self, maneuver: Maneuver) -> float:
        from ..engine.timeline import maneuver_active_duration

        resolved = [r for r in self.resolved_segments if r.maneuver_id == maneuver.id]
        if resolved:
            return max(r.end_s for r in resolved) - maneuver.start_time_s
        try:
            return maneuver_active_duration(maneuver, self.scenario_duration)
        except (ValueError, OverflowError):
            return 0.0

    def set_solution(self, solution):
        self.resolved_segments = solution.resolved_segments if solution is not None else ()
        for maneuver in self.maneuvers:
            self.refresh_by_id(maneuver.id)

    def select_by_id(self, maneuver_id: str) -> None:
        for row in range(self.list.count()):
            if self.list.item(row).data(Qt.ItemDataRole.UserRole) == maneuver_id:
                self.list.setCurrentRow(row)
                return

    def refresh_by_id(self, maneuver_id: str) -> None:
        """Refresh an editor-mutated segment without losing list selection."""
        maneuver = next((m for m in self.maneuvers if m.id == maneuver_id), None)
        if maneuver is None:
            return
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == maneuver_id:
                self._loading = True
                item.setText(self._format_item_label(maneuver))
                item.setCheckState(
                    Qt.CheckState.Checked if maneuver.enabled else Qt.CheckState.Unchecked
                )
                self._loading = False
                return

    def _current(self) -> typing.Optional[Maneuver]:
        item = self.list.currentItem()
        if not item:
            return None
        item_id = item.data(Qt.ItemDataRole.UserRole)
        return next((m for m in self.maneuvers if m.id == item_id), None)

    def _selected(self, *_) -> None:
        self.selection_changed.emit(self._current())

    def _item_changed(self, item: QListWidgetItem) -> None:
        if self._loading:
            return
        m = next((x for x in self.maneuvers if x.id == item.data(Qt.ItemDataRole.UserRole)), None)
        if m:
            clean_text = item.text().strip()
            # remove prefix tag if user preserved it or entered new
            if clean_text.startswith("[") and "]" in clean_text:
                clean_text = clean_text.split("]", 1)[1].strip()
            m.name = clean_text or m.name
            m.enabled = item.checkState() == Qt.CheckState.Checked
            self.changed.emit()

    def _show_add_menu(self) -> None:
        menu = QMenu(self)
        kinds = [
            ("Maintain Attitude (Hold / Stabilize)", self._create_default_hold),
            ("Reorientation (Slew)", self._create_default_slew),
            ("Periodic Scan (Pendulum / Earth Observation)", self._create_default_scan),
            ("Imported Profile (CSV)", self._create_default_custom),
        ]
        for title, factory in kinds:
            menu.addAction(title, lambda f=factory: self._append(f()))
        menu.exec(self.btn_add.mapToGlobal(self.btn_add.rect().bottomLeft()))

    def _show_presets_menu(self) -> None:
        menu = QMenu(self)
        for name, factory in PRESETS.items():
            menu.addAction(name, lambda f=factory: self._load_preset(f()))
        menu.exec(self.btn_presets.mapToGlobal(self.btn_presets.rect().bottomLeft()))

    def _load_preset(self, preset_obj: typing.Union[Maneuver, list[Maneuver]]) -> None:
        if isinstance(preset_obj, list):
            for m in preset_obj:
                self.maneuvers.append(m)
        else:
            self.maneuvers.append(preset_obj)
        self.load(self.maneuvers)
        self.list.setCurrentRow(self.list.count() - 1)
        self.changed.emit()

    def _create_default_hold(self) -> HoldManeuver:
        return HoldManeuver(name="Maintain attitude", duration_s=60.0)

    def _create_default_slew(self) -> SlewManeuver:
        return SlewManeuver(
            name="30° Roll Slew",
            start_time_s=10.0,
            target_roll_deg=30.0,
            axes=["Roll"],
            profile=ProfileKind.S_CURVE,
            max_rate_deg_s=2.0,
            max_accel_deg_s2=0.3,
            max_jerk_deg_s3=0.1,
        )

    def _create_default_scan(self) -> ScanManeuver:
        return ScanManeuver(
            name="Periodic Roll Scan",
            start_time_s=0.0,
            axis=Axis.ROLL,
            min_angle_deg=-30.0,
            max_angle_deg=30.0,
            profile=ProfileKind.TRIANGLE,
            repeat_mode=RepeatMode.ENTIRE_SIMULATION,
            define_by=DefineBy.RATE,
            max_rate_deg_s=1.0,
            period_s=120.0,
            initial_position=InitialPosition.CENTER,
            initial_direction=1,
        )

    def _create_default_custom(self) -> CustomManeuver:
        return CustomManeuver(name="Custom CSV Profile", duration_s=120.0)

    def _append(self, m: Maneuver) -> None:
        current = self._current()
        if self.sequential and current is not None:
            index = self.maneuvers.index(current) + 1
            m.start_time_s = current.start_time_s + self._duration(current)
            self.maneuvers.insert(index, m)
        else:
            index = len(self.maneuvers)
            self.maneuvers.append(m)
        self.load(self.maneuvers)
        self.list.setCurrentRow(index)
        self.changed.emit()

    def _duplicate(self) -> None:
        m = self._current()
        if m:
            copy = deepcopy(m)
            copy.id = uuid4().hex
            copy.name += " Copy"
            index = self.maneuvers.index(m)
            if self.sequential:
                copy.start_time_s = m.start_time_s + self._duration(m)
            self.maneuvers.insert(index + 1, copy)
            self.load(self.maneuvers)
            self.list.setCurrentRow(index + 1)
            self.changed.emit()

    def _delete(self) -> None:
        m = self._current()
        if m:
            self.maneuvers.remove(m)
            self.load(self.maneuvers)
            self.changed.emit()

    def _move(self, delta: int) -> None:
        maneuver = self._current()
        if maneuver is None:
            return
        old = self.maneuvers.index(maneuver)
        new = old + delta
        if not 0 <= new < len(self.maneuvers):
            return
        self.maneuvers[old], self.maneuvers[new] = self.maneuvers[new], self.maneuvers[old]
        self.load(self.maneuvers)
        self.list.setCurrentRow(new)
        self.changed.emit()
