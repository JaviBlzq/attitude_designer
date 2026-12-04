"""Hierarchical workflow navigation for the engineering desktop shell."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem


@dataclass(frozen=True)
class NavigationEntry:
    section: str
    key: str
    label: str


DEFAULT_ENTRIES = (
    NavigationEntry("PROJECT", "mission", "Mission"),
    NavigationEntry("PROJECT", "orbit", "Orbit"),
    NavigationEntry("SPACECRAFT", "spacecraft", "Properties"),
    NavigationEntry("SPACECRAFT", "attitude", "Attitude"),
    NavigationEntry("SPACECRAFT", "reaction_wheels", "Reaction Wheels"),
    NavigationEntry("SPACECRAFT", "sensor", "Sensor"),
    NavigationEntry("OPERATIONS", "timeline", "Timeline"),
    NavigationEntry("OPERATIONS", "fmc", "FMC"),
    NavigationEntry("ANALYSIS", "overview", "Overview"),
    NavigationEntry("ANALYSIS", "plots", "Plots"),
    NavigationEntry("ANALYSIS", "ground_map", "Ground Map"),
    NavigationEntry("ANALYSIS", "mission_3d", "Mission 3D"),
    NavigationEntry("ANALYSIS", "adcs", "ADCS"),
    NavigationEntry("OUTPUT", "export", "Export"),
)


class WorkflowNavigation(QTreeWidget):
    """Compact section tree with stable semantic page keys."""

    page_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("workflowNavigation")
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(12)
        self.setItemsExpandable(False)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumWidth(150)
        self.setMaximumWidth(230)
        self._items: dict[str, QTreeWidgetItem] = {}
        sections: dict[str, QTreeWidgetItem] = {}
        for entry in DEFAULT_ENTRIES:
            section = sections.get(entry.section)
            if section is None:
                section = QTreeWidgetItem([entry.section])
                section.setFlags(Qt.ItemFlag.ItemIsEnabled)
                section.setData(0, Qt.ItemDataRole.UserRole, "")
                font = section.font(0)
                font.setBold(True)
                font.setPointSize(max(7, font.pointSize() - 1))
                section.setFont(0, font)
                sections[entry.section] = section
                self.addTopLevelItem(section)
            item = QTreeWidgetItem([entry.label])
            item.setData(0, Qt.ItemDataRole.UserRole, entry.key)
            section.addChild(item)
            self._items[entry.key] = item
        self.expandAll()
        self.currentItemChanged.connect(self._selection_changed)
        self.set_current_page("mission")

    @property
    def page_keys(self) -> tuple[str, ...]:
        return tuple(self._items)

    def set_current_page(self, key: str) -> None:
        item = self._items.get(key)
        if item is not None and item is not self.currentItem():
            self.setCurrentItem(item)

    def _selection_changed(self, current, _previous) -> None:
        if current is None:
            return
        key = current.data(0, Qt.ItemDataRole.UserRole)
        if key:
            self.page_requested.emit(str(key))

    def set_compact(self, compact: bool) -> None:
        self.setMaximumWidth(172 if compact else 230)
        self.setMinimumWidth(132 if compact else 150)

    def set_page_visible(self, key: str, visible: bool) -> None:
        item = self._items.get(key)
        if item is not None:
            item.setHidden(not visible)


class LegacyTabFacade:
    """Small compatibility bridge for integrations written against the v3 tab shell."""

    def __init__(
        self,
        count: int,
        select: Callable[[int], None],
        labels: tuple[str, ...] = (),
    ):
        self._count = count
        self._select = select
        self._labels = labels
        self._visible = [True] * count

    def count(self) -> int:
        return self._count

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802 - Qt compatibility API
        self._select(index)

    def setTabVisible(self, _index: int, _visible: bool) -> None:  # noqa: N802
        if 0 <= _index < self._count:
            self._visible[_index] = bool(_visible)

    def isTabVisible(self, index: int) -> bool:  # noqa: N802
        return self._visible[index] if 0 <= index < self._count else False

    def tabText(self, index: int) -> str:  # noqa: N802
        return self._labels[index] if 0 <= index < len(self._labels) else ""
