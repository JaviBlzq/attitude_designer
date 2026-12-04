"""Compact graphical timeline showing maneuver channel occupancy and playback cursor."""

from __future__ import annotations

import typing

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..domain.fmc import FMCMode
from ..domain.maneuvers import CustomManeuver, HoldManeuver, ScanManeuver, SlewManeuver
from ..domain.project import Project
from ..engine.overlap import AxisInterval, find_overlaps
from ..engine.timeline import maneuver_active_duration
from . import theme
from .theme import (
    COLOR_PITCH,
    COLOR_ROLL,
    COLOR_YAW,
    SURFACE_1,
    SURFACE_2,
    TEXT_MUTED,
)


class TimelineWidget(QWidget):
    time_seek_requested = Signal(float)
    segment_selected = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(104)
        self.setMaximumHeight(128)
        self.project: typing.Optional[Project] = None
        self.current_time_s = 0.0
        self.duration_s = 120.0
        self.view_start_s = 0.0
        self.view_end_s = 120.0
        self.selected_id = ""
        self._hit_rects: list[tuple[QRectF, str]] = []
        self._dragging_scrub = False
        self.resolved_segments = ()
        self.setMouseTracking(True)
        self.setToolTip("Maneuver occupancy timeline (Click or drag to scrub time)")

    def set_project(self, project: Project) -> None:
        previous_duration = self.duration_s
        self.project = project
        self.duration_s = max(project.config.duration_s, 1.0)
        if (
            self.view_end_s <= self.view_start_s
            or self.view_end_s > self.duration_s
            or abs(previous_duration - self.duration_s) > 1e-12
        ):
            self.fit()
        # Keep semantic hit targets available while this workflow page is
        # hidden; the next paint replaces these placeholders with screen-space
        # rectangles.  This also supports keyboard/list selection before the
        # Timeline page is first visited.
        self._hit_rects = [
            (QRectF(), maneuver.id) for maneuver in project.maneuvers if maneuver.enabled
        ]
        self.update()

    def set_time(self, time_s: float) -> None:
        self.current_time_s = time_s
        self.update()

    def set_solution(self, solution) -> None:
        self.resolved_segments = solution.resolved_segments if solution is not None else ()
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            for rect, maneuver_id in reversed(self._hit_rects):
                if rect.contains(event.position()):
                    self.selected_id = maneuver_id
                    self.segment_selected.emit(maneuver_id)
                    self.update()
                    self._dragging_scrub = False
                    return
            self._dragging_scrub = True
            self._seek(event.position().x())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging_scrub and event.buttons() & Qt.MouseButton.LeftButton:
            self._seek(event.position().x())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._dragging_scrub = False
        super().mouseReleaseEvent(event)

    def select_segment(self, maneuver_id: str) -> None:
        self.selected_id = maneuver_id
        self.update()

    def fit(self) -> None:
        self.view_start_s = 0.0
        self.view_end_s = self.duration_s
        self.update()

    def zoom_in(self) -> None:
        self._zoom(0.5)

    def zoom_out(self) -> None:
        self._zoom(2.0)

    def _zoom(self, factor: float) -> None:
        span = max(self.view_end_s - self.view_start_s, 1e-9)
        new_span = min(self.duration_s, max(self.duration_s / 1000.0, span * factor))
        center = min(max(self.current_time_s, self.view_start_s), self.view_end_s)
        self.view_start_s = max(0.0, min(self.duration_s - new_span, center - new_span / 2.0))
        self.view_end_s = self.view_start_s + new_span
        self.update()

    def _seek(self, x: float) -> None:
        left = 48.0
        right = self.width() - 16.0
        w = max(right - left, 1.0)
        t = self.view_start_s + (x - left) / w * (self.view_end_s - self.view_start_s)
        t_clamped = max(self.view_start_s, min(self.view_end_s, t))
        self.time_seek_requested.emit(t_clamped)

    def paintEvent(self, _) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background
        painter.fillRect(self.rect(), QColor(SURFACE_1))

        left = 48.0
        right = self.width() - 16.0
        width = max(right - left, 10.0)
        view_span = max(self.view_end_s - self.view_start_s, 1e-9)

        channels = [
            ("Roll", COLOR_ROLL, 16.0),
            ("Pitch", COLOR_PITCH, 34.0),
            ("Yaw", COLOR_YAW, 52.0),
            ("FMC", theme.ACCENT_LIGHT, 70.0),
        ]

        # Channel labels & horizontal lanes
        font = QFont("Segoe UI", 8, QFont.Weight.Bold)
        painter.setFont(font)

        lane_height = 12.0
        for name, color, y in channels:
            painter.setPen(QColor(TEXT_MUTED))
            painter.drawText(
                QRectF(4.0, y - 2.0, 40.0, lane_height),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                name,
            )

            # Lane background track
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(SURFACE_2))
            painter.drawRoundedRect(QRectF(left, y, width, lane_height), 2.0, 2.0)

        # Collect intervals and check overlaps
        blocks: list[tuple[AxisInterval, str, str]] = []
        if self.project is not None:
            for m in self.project.maneuvers:
                if not m.enabled:
                    continue
                resolved = [r for r in self.resolved_segments if r.maneuver_id == m.id]
                try:
                    dur = maneuver_active_duration(m, self.duration_s)
                except (ValueError, OverflowError):
                    continue
                start = m.start_time_s
                end = min(start + dur, self.duration_s)
                if resolved:
                    end = min(max(r.end_s for r in resolved), self.duration_s)
                if isinstance(m, ScanManeuver):
                    blocks.append((AxisInterval(m.axis.value, start, end, m.name), m.id, "SCAN"))
                elif isinstance(m, SlewManeuver):
                    for ax in m.axes:
                        axis_end = next((r.end_s for r in resolved if r.axis == ax), end)
                        blocks.append(
                            (
                                AxisInterval(ax, start, min(axis_end, self.duration_s), m.name),
                                m.id,
                                "SLEW",
                            )
                        )
                elif isinstance(m, HoldManeuver):
                    for ax in m.axes:
                        blocks.append((AxisInterval(ax, start, end, m.name), m.id, "HOLD"))
                elif isinstance(m, CustomManeuver):
                    for ax in m.axes:
                        blocks.append((AxisInterval(ax, start, end, m.name), m.id, "CSV"))

        intervals = [
            block[0]
            for block in blocks
            if self.project is None
            or self.project.program_mode.value == "Sequential Attitude Program"
            or block[2] != "HOLD"
        ]
        overlaps = find_overlaps(intervals)
        overlap_intervals = {
            (ov[0].axis, ov[1].start_s, min(ov[0].end_s, ov[1].end_s)) for ov in overlaps
        }

        # Draw maneuver blocks
        self._hit_rects = []
        for interval, maneuver_id, kind in blocks:
            if interval.end_s < self.view_start_s or interval.start_s > self.view_end_s:
                continue
            y = 16.0 if interval.axis == "Roll" else (34.0 if interval.axis == "Pitch" else 52.0)
            col = (
                COLOR_ROLL
                if interval.axis == "Roll"
                else (COLOR_PITCH if interval.axis == "Pitch" else COLOR_YAW)
            )
            x0 = (
                left
                + ((max(interval.start_s, self.view_start_s) - self.view_start_s) / view_span)
                * width
            )
            x1 = (
                left
                + ((min(interval.end_s, self.view_end_s) - self.view_start_s) / view_span) * width
            )
            bw = max(x1 - x0, 2.0)

            # Bar fill
            rect = QRectF(x0, y + 1.0, bw, lane_height - 2.0)
            painter.setPen(
                QPen(
                    QColor(theme.TEXT_PRIMARY)
                    if maneuver_id == self.selected_id
                    else QColor(col).lighter(120),
                    2 if maneuver_id == self.selected_id else 1,
                )
            )
            fill = QColor(col)
            if kind == "HOLD":
                fill = fill.darker(150)
            elif kind == "CSV":
                fill = fill.lighter(125)
            painter.setBrush(QBrush(fill))
            painter.drawRoundedRect(rect, 2.0, 2.0)
            self._hit_rects.append((rect.adjusted(-2, -2, 2, 2), maneuver_id))
            if bw > 42:
                painter.setPen(QColor(theme.TEXT_PRIMARY))
                painter.setFont(QFont("Segoe UI", 7, QFont.Weight.Bold))
                painter.drawText(
                    rect.adjusted(3, 0, -2, 0),
                    Qt.AlignmentFlag.AlignVCenter,
                    kind + " " + interval.name,
                )

        # Draw conflict highlights
        for axis, s0, s1 in overlap_intervals:
            y = 16.0 if axis == "Roll" else (34.0 if axis == "Pitch" else 52.0)
            if s1 < self.view_start_s or s0 > self.view_end_s:
                continue
            x0 = left + ((max(s0, self.view_start_s) - self.view_start_s) / view_span) * width
            x1 = left + ((min(s1, self.view_end_s) - self.view_start_s) / view_span) * width
            painter.setPen(QPen(QColor(theme.ERROR_BORDER), 1))
            painter.setBrush(QBrush(QColor(theme.ERROR_BORDER), Qt.BrushStyle.DiagCrossPattern))
            painter.drawRect(QRectF(x0, y, max(x1 - x0, 2.0), lane_height))

        # FMC is an independent pointing overlay, not a Pitch maneuver block.
        fmc = self.project.fmc if self.project is not None else None
        if (
            fmc is not None
            and fmc.enabled
            and fmc.mode != FMCMode.OFF
            and fmc.end_time_s >= self.view_start_s
            and fmc.start_time_s <= self.view_end_s
        ):
            start = max(fmc.start_time_s, self.view_start_s)
            end = min(fmc.end_time_s, self.view_end_s)
            x0 = left + (start - self.view_start_s) / view_span * width
            x1 = left + (end - self.view_start_s) / view_span * width
            rect = QRectF(x0, 71.0, max(x1 - x0, 2.0), lane_height - 2.0)
            painter.setPen(QPen(QColor(theme.ACCENT_LIGHT), 1))
            painter.setBrush(QColor(theme.ACCENT_PRIMARY))
            painter.drawRoundedRect(rect, 2.0, 2.0)
            ramp = min(fmc.transition_time_s, max(0.0, (end - start) / 2.0))
            ramp_width = ramp / view_span * width
            painter.setBrush(QBrush(QColor(theme.ACCENT_LIGHT), Qt.BrushStyle.BDiagPattern))
            painter.drawRect(QRectF(x0, 71.0, ramp_width, lane_height - 2.0))
            painter.drawRect(QRectF(max(x0, x1 - ramp_width), 71.0, ramp_width, lane_height - 2.0))
            if rect.width() > 60:
                label = (
                    "GROUND LOCK"
                    if fmc.mode == FMCMode.GROUND_LOCK
                    else f"SLOWDOWN {100.0 * fmc.slowdown_factor:.0f}%"
                )
                painter.setPen(QColor(theme.TEXT_PRIMARY))
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)

        # Time ticks (0s, Mid, End)
        time_font = QFont("Segoe UI", 7)
        painter.setFont(time_font)
        painter.setPen(QColor(TEXT_MUTED))
        painter.drawText(QPointF(left, 12.0), f"{self.view_start_s:g}s")
        painter.drawText(
            QPointF(left + width / 2.0 - 15.0, 12.0),
            f"{(self.view_start_s + self.view_end_s) / 2.0:g}s",
        )
        painter.drawText(QPointF(right - 35.0, 12.0), f"{self.view_end_s:g}s")

        # Synchronized current time cursor
        cx = left + ((self.current_time_s - self.view_start_s) / view_span) * width
        cursor_color = QColor(theme.TEXT_PRIMARY)
        painter.setPen(QPen(cursor_color, 1.5))
        if self.view_start_s <= self.current_time_s <= self.view_end_s:
            painter.drawLine(QPointF(cx, 8.0), QPointF(cx, 90.0))
            # Cursor handle
            painter.setBrush(cursor_color)
            painter.setPen(Qt.PenStyle.NoPen)
            points = [QPointF(cx - 3.5, 7.0), QPointF(cx + 3.5, 7.0), QPointF(cx, 12.0)]
            painter.drawPolygon(points)
