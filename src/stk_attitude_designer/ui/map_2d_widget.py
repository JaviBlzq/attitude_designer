"""Offline Matplotlib ground-track and sensor-footprint view."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..domain.mission import MissionSolution
from . import theme


def split_track_at_antimeridian(
    lats: np.ndarray, lons: np.ndarray
) -> list[tuple[np.ndarray, np.ndarray]]:
    """Split a wrapped lon/lat polyline and interpolate exact dateline endpoints."""
    latitude = np.asarray(lats, dtype=float)
    longitude = np.asarray(lons, dtype=float)
    if latitude.shape != longitude.shape or latitude.ndim != 1:
        raise ValueError("Latitude and longitude must be equal-length 1D arrays")
    if len(latitude) == 0:
        return []
    segments: list[tuple[np.ndarray, np.ndarray]] = []
    current_lat = [float(latitude[0])]
    current_lon = [float(longitude[0])]
    for index in range(1, len(longitude)):
        previous_lon = float(longitude[index - 1])
        next_lon = float(longitude[index])
        delta = next_lon - previous_lon
        if abs(delta) > 180.0:
            boundary = 180.0 if delta < 0.0 else -180.0
            adjusted_next = next_lon + (360.0 if delta < 0.0 else -360.0)
            fraction = (boundary - previous_lon) / (adjusted_next - previous_lon)
            crossing_lat = float(
                latitude[index - 1] + fraction * (latitude[index] - latitude[index - 1])
            )
            current_lat.append(crossing_lat)
            current_lon.append(boundary)
            segments.append((np.asarray(current_lat), np.asarray(current_lon)))
            current_lat = [crossing_lat, float(latitude[index])]
            current_lon = [-boundary, next_lon]
        else:
            current_lat.append(float(latitude[index]))
            current_lon.append(next_lon)
    segments.append((np.asarray(current_lat), np.asarray(current_lon)))
    return segments


def _clip_vertical(points: np.ndarray, boundary: float, keep_greater: bool) -> np.ndarray:
    if len(points) == 0:
        return points
    result = []
    previous = points[-1]
    previous_inside = previous[0] >= boundary if keep_greater else previous[0] <= boundary
    for current in points:
        current_inside = current[0] >= boundary if keep_greater else current[0] <= boundary
        if current_inside != previous_inside:
            scale = (boundary - previous[0]) / (current[0] - previous[0])
            result.append([boundary, previous[1] + scale * (current[1] - previous[1])])
        if current_inside:
            result.append(current.tolist())
        previous, previous_inside = current, current_inside
    return np.asarray(result, dtype=float).reshape((-1, 2))


def split_polygon_at_antimeridian(lat_lon_deg: np.ndarray) -> list[np.ndarray]:
    """Clip a wrapped footprint into map-safe polygons in lon/lat order."""
    values = np.asarray(lat_lon_deg, dtype=float)
    if values.ndim != 2 or values.shape[1] != 2 or len(values) < 3:
        return []
    lat = values[:, 0]
    lon_unwrapped = np.rad2deg(np.unwrap(np.deg2rad(values[:, 1])))
    source = np.column_stack((lon_unwrapped, lat))
    polygons = []
    for shift in (-360.0, 0.0, 360.0):
        shifted = source.copy()
        shifted[:, 0] += shift
        clipped = _clip_vertical(shifted, -180.0, True)
        clipped = _clip_vertical(clipped, 180.0, False)
        if len(clipped) >= 3:
            polygons.append(clipped)
    return polygons


class GroundTrackMapWidget(QWidget):
    """Renderer-only map consuming orbit and footprint arrays from MissionSolution."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.solution: Optional[MissionSolution] = None
        self.current_index = 0
        self._trail: list[np.ndarray] = []
        self._polygon_cache: list[list[np.ndarray]] = []
        self._trail_start_index = 0
        root = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.fit_orbit_button = QPushButton("Fit Orbit")
        self.fit_footprint_button = QPushButton("Fit Footprint")
        self.global_button = QPushButton("Global Map")
        self.clear_trail_button = QPushButton("Clear Trail")
        self.show_trail = QCheckBox("Show Swath Trail")
        self.trail_mode = QComboBox()
        self.trail_mode.addItems(["Active FMC Window Only", "Past 30 Seconds", "Full Mission Pass"])
        self.hover_label = QLabel("Lat: —  Lon: —")
        self.aoi_button = QPushButton("Target / AOI")
        self.aoi_button.setEnabled(False)
        self.aoi_button.setToolTip(
            "Target catalogs and AOI access analysis are scheduled for v5.0."
        )
        for widget in (
            self.fit_orbit_button,
            self.fit_footprint_button,
            self.global_button,
            self.clear_trail_button,
            self.show_trail,
            self.trail_mode,
            self.aoi_button,
        ):
            controls.addWidget(widget)
        controls.addStretch()
        controls.addWidget(self.hover_label)
        root.addLayout(controls)

        self.empty_state = QLabel("No mission solution.\nConfigure the mission and run Calculate.")
        self.empty_state.setObjectName("groundMapEmptyState")
        self.empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_state.setStyleSheet(
            f"background:{theme.CANVAS_SURFACE}; color:{theme.TEXT_SECONDARY}; border:1px solid {theme.SURFACE_2}; padding:10px;"
        )
        root.addWidget(self.empty_state)

        self.figure = Figure(facecolor=theme.CANVAS_SURFACE, tight_layout=True)
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.axes = self.figure.add_subplot(111)
        root.addWidget(self.canvas, 1)
        self._style_axes()
        self._load_coastlines()

        self.past_collection = LineCollection([], colors=theme.ACCENT_PRIMARY, linewidths=1.5, alpha=0.8)
        self.future_collection = LineCollection(
            [], colors=theme.ACCENT_PRIMARY, linewidths=1.2, alpha=0.35, linestyles="dashed"
        )
        self.footprint_collection = PolyCollection(
            [], edgecolors=theme.VALID_BORDER, facecolors=f"{theme.STATUS_VALID}40", linewidths=2.0
        )
        self.trail_collection = PolyCollection([], edgecolors="none", facecolors=f"{theme.ACCENT_LIGHT}26")
        self.axes.add_collection(self.past_collection)
        self.axes.add_collection(self.future_collection)
        self.axes.add_collection(self.trail_collection)
        self.axes.add_collection(self.footprint_collection)
        (self.satellite_marker,) = self.axes.plot([], [], "o", color=theme.COLOR_LIMIT, markersize=6)
        (self.course_line,) = self.axes.plot([], [], color=theme.COLOR_LIMIT, linewidth=1.3)
        (self.boresight_marker,) = self.axes.plot([], [], "+", color=theme.STATUS_VALID, markersize=9)

        self.fit_orbit_button.clicked.connect(self.fit_orbit)
        self.fit_footprint_button.clicked.connect(self.fit_footprint)
        self.global_button.clicked.connect(self.global_view)
        self.clear_trail_button.clicked.connect(self.clear_trail)
        self.show_trail.toggled.connect(self._refresh_trail)
        self.trail_mode.currentIndexChanged.connect(self._refresh_trail)
        self.canvas.mpl_connect("motion_notify_event", self._mouse_moved)
        self.global_view()
        self.set_advanced_mode(False)

    def _style_axes(self):
        self.axes.set_facecolor(theme.CANVAS_SURFACE)
        self.axes.set_xlim(-180.0, 180.0)
        self.axes.set_ylim(-90.0, 90.0)
        self.axes.set_xlabel("Longitude [deg]", color=theme.TEXT_SECONDARY)
        self.axes.set_ylabel("Latitude [deg]", color=theme.TEXT_SECONDARY)
        self.axes.tick_params(colors=theme.TEXT_SECONDARY, labelsize=8)
        self.axes.set_xticks(np.arange(-180, 181, 30))
        self.axes.set_yticks(np.arange(-90, 91, 30))
        self.axes.grid(True, color=theme.SURFACE_1, alpha=0.5, linestyle="--", linewidth=0.5)
        self.axes.axhline(0.0, color=theme.SURFACE_3, linewidth=1.0)

    @staticmethod
    def coastline_path() -> Path:
        return Path(__file__).resolve().parents[1] / "resources" / "basemap" / "coastlines_110m.npz"

    def _load_coastlines(self):
        path = self.coastline_path()
        if not path.exists():
            self.coastline_segments = []
            self.empty_state.setText(
                f"Ground Map unavailable.\nOffline coastline asset is missing:\n{path}"
            )
            return
        with np.load(path) as data:
            lons = np.asarray(data["longitude_deg"], dtype=float)
            lats = np.asarray(data["latitude_deg"], dtype=float)
        valid = np.isfinite(lons) & np.isfinite(lats)
        starts = np.flatnonzero(valid & ~np.r_[False, valid[:-1]])
        ends = np.flatnonzero(valid & ~np.r_[valid[1:], False]) + 1
        self.coastline_segments = [
            np.column_stack((lons[a:b], lats[a:b])) for a, b in zip(starts, ends)
        ]
        coastlines = LineCollection(
            self.coastline_segments, colors=theme.SURFACE_2, linewidths=0.8, alpha=0.85, zorder=0
        )
        self.axes.add_collection(coastlines)

    @staticmethod
    def _mpl_segments(parts):
        return [np.column_stack((lon, lat)) for lat, lon in parts if len(lat) >= 2]

    def set_solution(self, solution: Optional[MissionSolution]) -> None:
        self.solution = solution
        self.current_index = 0
        self._trail.clear()
        self._polygon_cache.clear()
        self._trail_start_index = 0
        if solution is None or solution.orbit is None:
            self.past_collection.set_segments([])
            self.future_collection.set_segments([])
            self.footprint_collection.set_verts([])
            self.satellite_marker.set_data([], [])
            self.boresight_marker.set_data([], [])
            if self.coastline_segments:
                self.empty_state.setText(
                    "No mission solution.\nConfigure the mission and run Calculate."
                )
            self.empty_state.setVisible(True)
            self._draw_canvas()
            return
        if solution.mission_geometry is not None:
            self._polygon_cache = [
                split_polygon_at_antimeridian(item.boundary_lat_lon_deg)
                for item in solution.mission_geometry.footprints
            ]
            self.empty_state.setVisible(False)
        else:
            self._polygon_cache = [[] for _ in solution.time_s]
            self.empty_state.setText("Sensor footprint unavailable. Orbit ground track is shown.")
            self.empty_state.setVisible(True)
        self.set_time(float(solution.time_s[0]))

    def set_time(self, time_s: float) -> None:
        if self.solution is None or self.solution.orbit is None:
            return
        orbit = self.solution.orbit
        index = int(np.clip(np.searchsorted(orbit.time_s, time_s), 0, len(orbit.time_s) - 1))
        self.current_index = index
        past = split_track_at_antimeridian(orbit.lat_deg[: index + 1], orbit.lon_deg[: index + 1])
        future = split_track_at_antimeridian(orbit.lat_deg[index:], orbit.lon_deg[index:])
        self.past_collection.set_segments(self._mpl_segments(past))
        self.future_collection.set_segments(self._mpl_segments(future))
        lon, lat = float(orbit.lon_deg[index]), float(orbit.lat_deg[index])
        self.satellite_marker.set_data([lon], [lat])
        if index + 1 < len(orbit.time_s):
            lon2, lat2 = float(orbit.lon_deg[index + 1]), float(orbit.lat_deg[index + 1])
            delta = (lon2 - lon + 180.0) % 360.0 - 180.0
            self.course_line.set_data(
                [lon, lon + 2.0 * np.sign(delta or 1.0)], [lat, lat + np.sign(lat2 - lat) * 1.0]
            )
        geometry = self.solution.mission_geometry
        if geometry is not None:
            footprint = geometry.footprints[index]
            polygons = self._polygon_cache[index]
            self.footprint_collection.set_verts(polygons)
            if footprint.center is not None:
                self.boresight_marker.set_data(
                    [footprint.center.lon_deg], [footprint.center.lat_deg]
                )
                self.empty_state.setVisible(False)
            else:
                self.boresight_marker.set_data([], [])
                self.empty_state.setText("Sensor footprint unavailable at current time.")
                self.empty_state.setVisible(True)
        else:
            self.footprint_collection.set_verts([])
            self.boresight_marker.set_data([], [])
        if self.show_trail.isChecked():
            self._refresh_trail()
        self._draw_canvas()

    def _refresh_trail(self, *_):
        self._trail = []
        if self.show_trail.isChecked() and self.solution is not None:
            time = self.solution.time_s
            mode = self.trail_mode.currentText()
            if mode == "Full Mission Pass":
                indices = range(self._trail_start_index, len(time))
            elif mode == "Past 30 Seconds":
                first = int(np.searchsorted(time, time[self.current_index] - 30.0))
                indices = range(max(first, self._trail_start_index), self.current_index + 1)
            else:
                config = self.solution.fmc.config if self.solution.fmc is not None else None
                if config is None:
                    indices = range(0)
                else:
                    first = int(np.searchsorted(time, config.start_time_s, side="left"))
                    last = int(np.searchsorted(time, config.end_time_s, side="right"))
                    indices = range(max(first, self._trail_start_index), last)
            self._trail = [polygon for index in indices for polygon in self._polygon_cache[index]]
        self.trail_collection.set_verts(self._trail)
        self._draw_canvas()

    def clear_trail(self):
        self._trail_start_index = self.current_index + 1
        self._refresh_trail()

    def global_view(self):
        self.axes.set_xlim(-180.0, 180.0)
        self.axes.set_ylim(-90.0, 90.0)
        self._draw_canvas()

    def fit_orbit(self):
        if self.solution is None or self.solution.orbit is None:
            return
        lat = self.solution.orbit.lat_deg
        lon = self.solution.orbit.lon_deg
        margin_lon = max(2.0, 0.1 * float(np.ptp(lon)))
        margin_lat = max(2.0, 0.1 * float(np.ptp(lat)))
        self.axes.set_xlim(
            max(-180.0, float(np.min(lon)) - margin_lon),
            min(180.0, float(np.max(lon)) + margin_lon),
        )
        self.axes.set_ylim(
            max(-90.0, float(np.min(lat)) - margin_lat), min(90.0, float(np.max(lat)) + margin_lat)
        )
        self._draw_canvas()

    def fit_footprint(self):
        if self.solution is None or self.solution.mission_geometry is None:
            return
        footprint = self.solution.mission_geometry.footprints[self.current_index]
        if footprint.center is None:
            return
        lat, lon = footprint.center.lat_deg, footprint.center.lon_deg
        lat_span = 100.0 / 111.0
        lon_span = min(30.0, lat_span / max(np.cos(np.deg2rad(lat)), 0.05))
        self.axes.set_xlim(max(-180.0, lon - lon_span), min(180.0, lon + lon_span))
        self.axes.set_ylim(max(-90.0, lat - lat_span), min(90.0, lat + lat_span))
        self._draw_canvas()

    def set_advanced_mode(self, advanced: bool) -> None:
        for widget in (self.clear_trail_button, self.show_trail, self.trail_mode, self.aoi_button):
            widget.setVisible(advanced)

    def _mouse_moved(self, event):
        if event.inaxes is self.axes and event.xdata is not None and event.ydata is not None:
            self.hover_label.setText(f"Lat: {event.ydata:+.3f}°  Lon: {event.xdata:+.3f}°")

    def _draw_canvas(self) -> None:
        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            self.canvas.draw()
        else:
            self.canvas.draw_idle()

    def closeEvent(self, event):
        # Matplotlib 3.7 schedules draw_idle through Qt; finish it before the
        # canvas C++ object is deleted (notably under pytest-qt/Python 3.9).
        if getattr(self.canvas, "_draw_pending", False):
            self.canvas.draw()
        super().closeEvent(event)
