"""Embedded PyVistaQt attitude viewer consuming an AttitudeSolution with aerospace camera controls."""

from __future__ import annotations

import os
import typing

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from scipy.spatial.transform import Rotation, Slerp

from ..adcs.inertia import SpacecraftGeometry
from ..domain.mission import MissionSolution
from ..domain.solution import AttitudeSolution
from ..geometry.wgs84 import WGS84_A, WGS84_B
from ..stk.conventions import StkConventions
from ..ui import theme
from .model_loader import load_model


def make_slender_arrow(
    direction: tuple[float, float, float],
    scale: float = 1.0,
    shaft_radius: float = 0.012,
    tip_length: float = 0.14,
    tip_radius: float = 0.035,
):
    """Build an aerospace-style slender vector arrow with fine tip and shaft proportions."""
    import pyvista as pv

    return pv.Arrow(
        start=(0, 0, 0),
        direction=direction,
        scale=scale,
        shaft_radius=shaft_radius,
        tip_length=tip_length,
        tip_radius=tip_radius,
        shaft_resolution=24,
        tip_resolution=24,
    )


class AttitudeViewer(QWidget):
    """Read-only presentation consumer of attitude and mission solutions."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        self.solution: typing.Optional[AttitudeSolution] = None
        self.mission_solution: typing.Optional[MissionSolution] = None
        self.alignment = [0.0, 0.0, 0.0]
        self.boresight_axis = "+Z"
        self.geometry = SpacecraftGeometry()
        self.model_path = ""
        self.vector_scale = 1.0
        self.current_time_s = 0.0
        self._slerp = None
        self._plotter = self._actor = self._boresight_actor = self._nadir_actor = self._ref_axes = (
            None
        )
        self._body_axes: list[object] = []
        self._vvlh_axes: list[object] = []
        self._wheel_axes: list[object] = []
        self._cached_wheels = []
        self._wheel_signature = None
        self._alignment_key = None
        self._alignment_rotation = Rotation.identity()
        self._boresight_key = None
        self._boresight_alignment = Rotation.identity()
        self._last_attitude = Rotation.identity()
        self._grid_visible = True
        self._mission_scene_signature = None
        self._earth_actor = self._orbit_actor = self._frustum_actor = None
        self._footprint_actor = self._coastline_actor = None
        self._earth_grid_actors: list[object] = []
        self.frustum_points = self.frustum_polydata = None
        self.footprint_points = self.footprint_polydata = None
        self.camera_mode = "earth_overview"
        self.render_error = ""

        # Bar 1: Camera Presets
        cam_bar = QHBoxLayout()
        cam_bar.setContentsMargins(4, 2, 4, 2)
        cam_bar.setSpacing(3)

        lbl_cam = QLabel("Camera:")
        lbl_cam.setStyleSheet(f"font-weight: 600; color: {theme.TEXT_SECONDARY}; font-size: 10px;")
        cam_bar.addWidget(lbl_cam)

        self.btn_iso = QPushButton("Earth Overview")
        self.btn_follow = QPushButton("Follow Satellite")
        self.btn_vel = QPushButton("Orbit Plane")
        self.btn_nadir = QPushButton("Nadir")
        self.btn_payload = QPushButton("Payload View")
        self.btn_reset = QPushButton("Spacecraft Close-up")

        self.camera_combo = QComboBox()
        self.camera_combo.setObjectName("missionCameraPreset")
        self.camera_combo.addItems(
            (
                "Earth Overview",
                "Follow Satellite",
                "Orbit Plane",
                "Nadir",
                "Payload View",
                "Spacecraft Close-up",
            )
        )
        camera_keys = (
            "earth_overview",
            "follow_satellite",
            "orbit_plane",
            "nadir",
            "payload",
            "spacecraft_closeup",
        )
        self.camera_combo.currentIndexChanged.connect(
            lambda index: self.set_camera_preset(camera_keys[index])
        )
        cam_bar.addWidget(self.camera_combo)

        for btn in (
            self.btn_iso,
            self.btn_follow,
            self.btn_nadir,
            self.btn_vel,
            self.btn_payload,
            self.btn_reset,
        ):
            btn.setStyleSheet("padding: 2px 6px; font-size: 10px;")
            btn.setVisible(False)

        self.btn_iso.clicked.connect(lambda: self.set_camera_preset("earth_overview"))
        self.btn_follow.clicked.connect(lambda: self.set_camera_preset("follow_satellite"))
        self.btn_vel.clicked.connect(lambda: self.set_camera_preset("orbit_plane"))
        self.btn_nadir.clicked.connect(lambda: self.set_camera_preset("nadir"))
        self.btn_payload.clicked.connect(lambda: self.set_camera_preset("payload"))
        self.btn_reset.clicked.connect(lambda: self.set_camera_preset("spacecraft_closeup"))

        cam_bar.addStretch()
        layout.addLayout(cam_bar)

        # Bar 2: Vector Toggles & Scale Control
        vec_bar = QHBoxLayout()
        vec_bar.setContentsMargins(4, 1, 4, 1)
        vec_bar.setSpacing(3)

        lbl_vec = QLabel("Vectors:")
        lbl_vec.setStyleSheet(f"font-weight: 600; color: {theme.TEXT_SECONDARY}; font-size: 10px;")
        vec_bar.addWidget(lbl_vec)

        self.btn_toggle_body = QPushButton("Body")
        self.btn_toggle_body.setCheckable(True)
        self.btn_toggle_body.setChecked(False)
        self.btn_toggle_body.toggled.connect(self.toggle_body_axes)

        self.btn_toggle_vvlh = QPushButton("VVLH")
        self.btn_toggle_vvlh.setCheckable(True)
        self.btn_toggle_vvlh.setChecked(False)
        self.btn_toggle_vvlh.toggled.connect(self.toggle_vvlh_axes)

        self.btn_toggle_boresight = QPushButton("Boresight")
        self.btn_toggle_boresight.setCheckable(True)
        self.btn_toggle_boresight.setChecked(True)
        self.btn_toggle_boresight.toggled.connect(self.toggle_boresight)

        self.btn_toggle_nadir = QPushButton("Nadir")
        self.btn_toggle_nadir.setCheckable(True)
        self.btn_toggle_nadir.setChecked(True)
        self.btn_toggle_nadir.toggled.connect(self.toggle_nadir)

        self.btn_toggle_wheels = QPushButton("Wheels")
        self.btn_toggle_wheels.setCheckable(True)
        self.btn_toggle_wheels.setChecked(False)
        self.btn_toggle_wheels.toggled.connect(self.toggle_wheel_axes)

        self.btn_toggle_grid = QPushButton("Grid")
        self.btn_toggle_grid.setCheckable(True)
        self.btn_toggle_grid.setChecked(True)
        self.btn_toggle_grid.toggled.connect(self.toggle_grid)

        for btn in (
            self.btn_toggle_body,
            self.btn_toggle_vvlh,
            self.btn_toggle_boresight,
            self.btn_toggle_nadir,
            self.btn_toggle_wheels,
            self.btn_toggle_grid,
        ):
            btn.setStyleSheet("padding: 1px 5px; font-size: 10px;")
            vec_bar.addWidget(btn)

        vec_bar.addSpacing(6)
        lbl_scale = QLabel("Scale:")
        lbl_scale.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 10px;")
        vec_bar.addWidget(lbl_scale)
        self.spin_scale = QDoubleSpinBox()
        self.spin_scale.setRange(0.4, 3.0)
        self.spin_scale.setSingleStep(0.1)
        self.spin_scale.setValue(1.0)
        self.spin_scale.setSuffix("x")
        self.spin_scale.setDecimals(1)
        self.spin_scale.setStyleSheet("font-size: 10px; max-width: 55px;")
        self.spin_scale.valueChanged.connect(self.set_vector_scale)
        vec_bar.addWidget(self.spin_scale)

        vec_bar.addStretch()
        layout.addLayout(vec_bar)

        layer_bar = QHBoxLayout()
        layer_bar.setContentsMargins(4, 1, 4, 1)
        layer_bar.addWidget(QLabel("Mission layers:"))
        self.layer_buttons = {}
        for name, checked in (
            ("Earth", True),
            ("Orbit", True),
            ("Satellite", True),
            ("Frustum", True),
            ("Footprint", True),
        ):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setChecked(checked)
            button.setStyleSheet("padding: 1px 5px; font-size: 10px;")
            button.toggled.connect(
                lambda visible, layer=name: self.set_layer_visible(layer, visible)
            )
            self.layer_buttons[name] = button
            layer_bar.addWidget(button)
        layer_bar.addStretch()
        layout.addLayout(layer_bar)

        # Telemetry HUD
        self.overlay = QLabel("No attitude solution loaded")
        self.overlay.setStyleSheet(
            f"background-color: {theme.CANVAS_SURFACE}; color: {theme.TEXT_PRIMARY}; padding: 5px 8px; font-family: Consolas, monospace; "
            f"border: 1px solid {theme.SURFACE_1}; border-radius: 4px; font-size: 10px;"
        )

        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            self.render_error = "Offscreen Qt platform does not provide a native OpenGL context."
            self.diagnostic_panel = QLabel(
                "3D Mission View unavailable.\nOpenGL/VTK initialization was skipped in offscreen mode."
            )
            self.diagnostic_panel.setObjectName("mission3dDiagnostic")
            self.diagnostic_panel.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self.diagnostic_panel, 1)
            layout.addWidget(self.overlay)
            return

        try:
            from pyvistaqt import QtInteractor

            self._plotter = QtInteractor(self)
            layout.addWidget(self._plotter.interactor, 1)
            layout.addWidget(self.overlay)

            self._plotter.set_background(theme.CANVAS_SURFACE)
            self._plotter.show_grid(color=theme.SURFACE_2)
            self._ref_axes = self._plotter.add_axes(line_width=2)

            mesh, _ = load_model("", self.geometry)
            self._actor = self._plotter.add_mesh(
                mesh, color="#c9d6df", metallic=0.35, smooth_shading=True
            )

            self._rebuild_vector_actors()

            self._plotter.camera_position = "iso"
            self._plotter.reset_camera()
        except Exception as exc:  # noqa: BLE001 - graphics backend fallback boundary
            self.render_error = str(exc)
            self.diagnostic_panel = QLabel(
                f"3D Mission View unavailable.\nOpenGL/VTK initialization failed.\n\n{exc}"
            )
            self.diagnostic_panel.setObjectName("mission3dDiagnostic")
            self.diagnostic_panel.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self.diagnostic_panel, 1)

    def _rebuild_vector_actors(self) -> None:
        """Construct the static vector meshes; playback changes actor transforms only."""
        if self._plotter is None:
            return

        # Remove old actors
        if self._boresight_actor is not None:
            self._plotter.remove_actor(self._boresight_actor)
            self._boresight_actor = None
        if self._nadir_actor is not None:
            self._plotter.remove_actor(self._nadir_actor)
            self._nadir_actor = None
        for actor in self._body_axes:
            self._plotter.remove_actor(actor)
        self._body_axes.clear()
        for actor in self._vvlh_axes:
            self._plotter.remove_actor(actor)
        self._vvlh_axes.clear()

        # 1. Boresight vector (slender golden arrow)
        arrow_bs = make_slender_arrow(direction=(0, 0, 1), scale=2.0)
        self._boresight_actor = self._plotter.add_mesh(arrow_bs, color=theme.COLOR_LIMIT, opacity=0.9)
        self._boresight_actor.SetVisibility(self.btn_toggle_boresight.isChecked())

        # 2. Nadir vector (slender cyan arrow along +Z reference)
        arrow_nadir = make_slender_arrow(direction=(0, 0, 1), scale=1.9)
        self._nadir_actor = self._plotter.add_mesh(arrow_nadir, color=theme.ACCENT_LIGHT, opacity=0.7)
        self._nadir_actor.SetVisibility(self.btn_toggle_nadir.isChecked())

        # 3. Slender Body Axes (+X: Red, +Y: Green, +Z: Blue)
        for direction, color in (
            ((1, 0, 0), theme.ERROR_BORDER),
            ((0, 1, 0), theme.COLOR_PITCH),
            ((0, 0, 1), theme.COLOR_YAW),
        ):
            axis_mesh = make_slender_arrow(direction=direction, scale=1.5)
            actor = self._plotter.add_mesh(axis_mesh, color=color, opacity=0.95)
            actor.SetVisibility(self.btn_toggle_body.isChecked())
            self._body_axes.append(actor)

        # 4. VVLH Reference Triad (subtle semi-transparent triad fixed at origin)
        for direction, color in (
            ((1, 0, 0), theme.STATUS_ERROR),
            ((0, 1, 0), theme.STATUS_VALID),
            ((0, 0, 1), theme.COLOR_YAW),
        ):
            vvlh_mesh = make_slender_arrow(
                direction=direction,
                scale=1.7,
                shaft_radius=0.008,
                tip_length=0.12,
                tip_radius=0.025,
            )
            actor = self._plotter.add_mesh(vvlh_mesh, color=color, opacity=0.45)
            actor.SetVisibility(self.btn_toggle_vvlh.isChecked())
            self._vvlh_axes.append(actor)

        # 5. Rebuild reaction wheels
        if self._cached_wheels:
            self.set_wheel_axes(self._cached_wheels)
        self._update_actor_transforms(self._last_attitude)

    def set_vector_scale(self, scale: float) -> None:
        self.vector_scale = float(scale)
        if self.solution is not None:
            self.set_time(self.current_time_s)
        elif self._plotter is not None:
            self._update_actor_transforms(self._last_attitude)
            self._plotter.render()

    def set_camera_preset(self, preset: str) -> None:
        if self._plotter is None:
            return
        aliases = {"iso": "earth_overview", "xy": "nadir", "yz": "orbit_plane"}
        preset = aliases.get(preset, preset)
        self.camera_mode = preset
        try:
            if self.mission_solution is None or self.mission_solution.orbit is None:
                self._plotter.camera_position = "iso" if preset == "earth_overview" else preset
                self._plotter.reset_camera()
                self._plotter.render()
                return
            self._update_mission_camera(self.current_time_s)
            self._plotter.render()
        except Exception:  # noqa: BLE001 - optional rendering backend is non-critical
            return

    def set_payload_view(self) -> None:
        """Align camera along the boresight line of sight looking forward."""
        self.set_camera_preset("payload")

    def reset_camera(self) -> None:
        self.set_camera_preset("earth_overview")

    def set_model(
        self,
        path: str,
        alignment: list[float],
        geometry: typing.Optional[SpacecraftGeometry] = None,
    ) -> typing.Optional[str]:
        new_geometry = geometry if geometry is not None else self.geometry
        model_changed = path != self.model_path or new_geometry != self.geometry
        self.alignment = list(alignment)
        self.geometry = new_geometry
        if not model_changed:
            self._update_actor_transforms(self._last_attitude)
            if self._plotter is not None:
                self._plotter.render()
            return None
        self.model_path = path
        if self._plotter is None:
            return "3D rendering unavailable; calculations remain fully operational"
        mesh, warning = load_model(path, self.geometry)
        if self._actor is not None:
            self._plotter.remove_actor(self._actor)
        self._actor = self._plotter.add_mesh(
            mesh, color="#c9d6df", metallic=0.35, smooth_shading=True
        )
        self._update_actor_transforms(self._last_attitude)
        return warning

    def update_geometry(self, geometry: SpacecraftGeometry) -> None:
        if geometry == self.geometry:
            return
        if self._plotter is not None and not self.model_path:
            self.set_model("", self.alignment, geometry)
        else:
            self.geometry = geometry

    def set_solution(self, solution) -> None:
        """Accept the unified mission result, retaining legacy attitude-only support."""
        if solution is None:
            self.mission_solution = None
            self.solution = None
            self._slerp = None
            self._remove_mission_scene()
            self.overlay.setText("No mission solution. Configure the mission and run Calculate.")
            return
        if isinstance(solution, MissionSolution):
            self.mission_solution = solution
            self.solution = solution.programmed_attitude
            if solution.final_attitude is not None:
                rotations = Rotation.from_quat(solution.final_attitude.quaternion_xyzw.copy())
                self._slerp = Slerp(solution.time_s, rotations)
            elif self.solution is not None:
                rotations = StkConventions.from_stk_quaternions(self.solution.quaternion_stk)
                self._slerp = Slerp(self.solution.time_s, rotations)
            self._build_mission_scene()
            if len(solution.time_s):
                self.set_time(float(solution.time_s[0]))
            return
        self.mission_solution = None
        self.solution = solution
        rotations = StkConventions.from_stk_quaternions(solution.quaternion_stk)
        self._slerp = Slerp(solution.time_s, rotations)
        self.set_time(float(solution.time_s[0]))

    def _remove_mission_scene(self) -> None:
        if self._plotter is not None:
            for actor in (
                self._earth_actor,
                self._orbit_actor,
                self._frustum_actor,
                self._footprint_actor,
                self._coastline_actor,
            ):
                if actor is not None:
                    self._plotter.remove_actor(actor)
            for actor in self._earth_grid_actors:
                self._plotter.remove_actor(actor)
        self._earth_grid_actors.clear()
        self._earth_actor = self._orbit_actor = self._frustum_actor = None
        self._footprint_actor = self._coastline_actor = None
        self.frustum_points = self.frustum_polydata = None
        self.footprint_points = self.footprint_polydata = None

    def _build_mission_scene(self) -> None:
        self._remove_mission_scene()
        mission = self.mission_solution
        if self._plotter is None or mission is None or mission.orbit is None:
            return
        import pyvista as pv

        earth = pv.Sphere(radius=1.0, theta_resolution=96, phi_resolution=48)
        earth.points *= np.array([WGS84_A / 1000.0, WGS84_A / 1000.0, WGS84_B / 1000.0])
        self._earth_actor = self._plotter.add_mesh(
            earth, color="#161d27", smooth_shading=True, ambient=0.25, specular=0.15
        )
        self._add_earth_grid(pv)
        orbit_points = np.asarray(mission.orbit.r_ecef_m, dtype=float) / 1000.0
        self._orbit_actor = self._plotter.add_mesh(
            pv.lines_from_points(orbit_points), color=theme.ACCENT_PRIMARY, line_width=2
        )
        self._add_coastline_drape(pv)
        if mission.mission_geometry is not None:
            count = max(
                3,
                max(
                    (len(item.boundary_ecef_m) for item in mission.mission_geometry.footprints),
                    default=4,
                ),
            )
            points = np.zeros((count + 1, 3), dtype=float)
            faces = []
            for index in range(count):
                faces.extend((3, 0, index + 1, (index + 1) % count + 1))
            self.frustum_polydata = pv.PolyData(points, np.asarray(faces))
            self.frustum_points = self.frustum_polydata.points
            self._frustum_actor = self._plotter.add_mesh(
                self.frustum_polydata,
                color=theme.ACCENT_PRIMARY,
                opacity=0.20,
                show_edges=True,
                edge_color=theme.ACCENT_LIGHT,
            )
            footprint_faces = np.r_[count, np.arange(count)]
            self.footprint_polydata = pv.PolyData(np.zeros((count, 3)), footprint_faces)
            self.footprint_points = self.footprint_polydata.points
            self._footprint_actor = self._plotter.add_mesh(
                self.footprint_polydata,
                color=theme.VALID_BORDER,
                opacity=0.30,
                show_edges=True,
                edge_color=theme.VALID_BORDER,
            )
        for layer, button in self.layer_buttons.items():
            self.set_layer_visible(layer, button.isChecked())
        self.set_camera_preset("earth_overview")

    def _add_earth_grid(self, pv) -> None:
        a = WGS84_A / 1000.0 * 1.0004
        b = WGS84_B / 1000.0 * 1.0004
        samples = np.deg2rad(np.linspace(-180.0, 180.0, 181))
        for latitude in range(-60, 61, 30):
            phi = np.deg2rad(latitude)
            points = np.column_stack(
                (
                    a * np.cos(phi) * np.cos(samples),
                    a * np.cos(phi) * np.sin(samples),
                    np.full_like(samples, b * np.sin(phi)),
                )
            )
            actor = self._plotter.add_mesh(
                pv.lines_from_points(points),
                color=theme.ACCENT_LIGHT if latitude == 0 else theme.SURFACE_1,
                line_width=2 if latitude == 0 else 1,
            )
            self._earth_grid_actors.append(actor)
        latitude = np.deg2rad(np.linspace(-90.0, 90.0, 91))
        for longitude in range(-150, 181, 30):
            lam = np.deg2rad(longitude)
            points = np.column_stack(
                (
                    a * np.cos(latitude) * np.cos(lam),
                    a * np.cos(latitude) * np.sin(lam),
                    b * np.sin(latitude),
                )
            )
            self._earth_grid_actors.append(
                self._plotter.add_mesh(pv.lines_from_points(points), color=theme.SURFACE_1, line_width=1)
            )

    def _add_coastline_drape(self, pv) -> None:
        from pathlib import Path

        path = Path(__file__).resolve().parents[1] / "resources" / "basemap" / "coastlines_110m.npz"
        if not path.exists():
            return
        with np.load(path) as data:
            lon = np.asarray(data["longitude_deg"], dtype=float)
            lat = np.asarray(data["latitude_deg"], dtype=float)
        radius_a = WGS84_A / 1000.0 * 1.0003
        radius_b = WGS84_B / 1000.0 * 1.0003
        pieces = []
        valid = np.isfinite(lon) & np.isfinite(lat)
        starts = np.flatnonzero(valid & ~np.r_[False, valid[:-1]])
        ends = np.flatnonzero(valid & ~np.r_[valid[1:], False]) + 1
        for first, last in zip(starts, ends):
            phi, lam = np.deg2rad(lat[first:last]), np.deg2rad(lon[first:last])
            points = np.column_stack(
                (
                    radius_a * np.cos(phi) * np.cos(lam),
                    radius_a * np.cos(phi) * np.sin(lam),
                    radius_b * np.sin(phi),
                )
            )
            if len(points) >= 2:
                pieces.append(pv.lines_from_points(points))
        if pieces:
            combined = pieces[0]
            for piece in pieces[1:]:
                combined = combined.merge(piece)
            self._coastline_actor = self._plotter.add_mesh(combined, color=theme.SURFACE_2, line_width=1)

    @staticmethod
    def _vtk_matrix(values: np.ndarray):
        import vtk

        matrix = vtk.vtkMatrix4x4()
        for row in range(4):
            for column in range(4):
                matrix.SetElement(row, column, float(values[row, column]))
        return matrix

    def _set_actor_matrix(
        self, actor, rotation: np.ndarray, position_km: np.ndarray, scale: float = 0.001
    ) -> None:
        if actor is None:
            return
        matrix = np.eye(4)
        matrix[:3, :3] = rotation * scale  # model/vector assets use metres; scene uses km
        matrix[:3, 3] = position_km
        actor.SetUserMatrix(self._vtk_matrix(matrix))

    def _update_mission_frame(self, index: int) -> None:
        mission = self.mission_solution
        if mission is None or mission.orbit is None:
            return
        orbit = mission.orbit
        position = np.asarray(orbit.r_ecef_m[index], dtype=float) / 1000.0
        if mission.final_attitude is not None:
            body_to_ecef = (
                orbit.r_ecef_to_vvlh[index].T @ mission.final_attitude.body_to_vvlh[index]
            )
        else:
            body_to_ecef = np.eye(3)
        model_rotation = body_to_ecef @ self._cached_alignment().as_matrix()
        self._set_actor_matrix(self._actor, model_rotation, position)
        for actor in (*self._body_axes, *self._wheel_axes):
            self._set_actor_matrix(actor, body_to_ecef, position, 0.001 * self.vector_scale)
        if self._boresight_actor is not None:
            boresight_rotation = body_to_ecef @ self._cached_boresight_alignment().as_matrix()
            self._set_actor_matrix(
                self._boresight_actor,
                boresight_rotation,
                position,
                0.001 * self.vector_scale,
            )
        vvlh_to_ecef = orbit.r_ecef_to_vvlh[index].T
        if self._nadir_actor is not None:
            self._set_actor_matrix(
                self._nadir_actor,
                vvlh_to_ecef,
                position,
                0.001 * self.vector_scale,
            )
        for actor in self._vvlh_axes:
            self._set_actor_matrix(actor, vvlh_to_ecef, position, 0.001 * self.vector_scale)
        geometry = mission.mission_geometry
        if geometry is not None and self.frustum_polydata is not None:
            footprint = geometry.footprints[index]
            boundary = np.asarray(footprint.boundary_ecef_m, dtype=float) / 1000.0
            count = len(self.frustum_polydata.points) - 1
            valid = len(boundary) == count
            if not valid:
                end = position + np.asarray(footprint.boresight_ray_ecef) * 2000.0
                boundary = np.repeat(end[None, :], count, axis=0)
            self.frustum_polydata.points[0] = position
            self.frustum_polydata.points[1:] = boundary
            self.frustum_polydata.Modified()
            self._frustum_actor.GetProperty().SetColor(
                *(0.027, 0.517, 0.78) if valid else (0.96, 0.62, 0.04)
            )
            self.footprint_polydata.points[:] = boundary
            self.footprint_polydata.Modified()
            self._footprint_actor.SetVisibility(
                valid and self.layer_buttons["Footprint"].isChecked()
            )
        self._update_mission_camera(float(orbit.time_s[index]))

    def _update_mission_camera(self, time_s: float) -> None:
        mission = self.mission_solution
        if self._plotter is None or mission is None or mission.orbit is None:
            return
        orbit = mission.orbit
        index = int(np.clip(np.searchsorted(orbit.time_s, time_s), 0, len(orbit.time_s) - 1))
        position = np.asarray(orbit.r_ecef_m[index], dtype=float) / 1000.0
        radial = position / np.linalg.norm(position)
        # OrbitStateSeries arrays are immutable. np.asarray and indexing may
        # retain that read-only backing, so camera vectors must be derived by
        # non-mutating expressions rather than normalized in place.
        velocity = np.asarray(orbit.v_ecef_m_s[index], dtype=float)
        velocity_hat = velocity / max(np.linalg.norm(velocity), 1e-12)
        mode = self.camera_mode
        if mode == "earth_overview":
            self._plotter.camera_position = [(25500, 18000, 14000), (0, 0, 0), (0, 0, 1)]
        elif mode == "follow_satellite":
            self._plotter.camera_position = [
                position - 50 * velocity_hat + 20 * radial,
                position,
                radial,
            ]
        elif mode == "orbit_plane":
            normal = np.cross(position, velocity_hat)
            normal_hat = normal / max(np.linalg.norm(normal), 1e-12)
            self._plotter.camera_position = [normal_hat * 25000, (0, 0, 0), radial]
        elif mode == "nadir":
            self._plotter.camera_position = [
                position + 200 * radial,
                (0, 0, 0),
                velocity_hat,
            ]
        elif mode == "payload" and mission.mission_geometry is not None:
            ray = mission.mission_geometry.footprints[index].boresight_ray_ecef
            self._plotter.camera_position = [position, position + ray * 1000.0, radial]
        elif mode == "spacecraft_closeup":
            self._plotter.camera_position = [
                position + 0.005 * (radial - velocity_hat),
                position,
                radial,
            ]

    def set_layer_visible(self, layer: str, visible: bool) -> None:
        actor = {
            "Earth": self._earth_actor,
            "Orbit": self._orbit_actor,
            "Satellite": self._actor,
            "Frustum": self._frustum_actor,
            "Footprint": self._footprint_actor,
        }.get(layer)
        if actor is not None:
            actor.SetVisibility(bool(visible))
            if layer == "Earth":
                for grid_actor in self._earth_grid_actors:
                    grid_actor.SetVisibility(bool(visible))
                if self._coastline_actor is not None:
                    self._coastline_actor.SetVisibility(bool(visible))
            if self._plotter is not None:
                self._plotter.render()

    def set_wheel_axes(self, wheels) -> None:
        """Display configured wheel axes as subtle body-fixed arrows."""
        signature = tuple(
            (wheel.name, wheel.enabled, *np.asarray(wheel.axis, dtype=float).tolist())
            for wheel in wheels
        )
        self._cached_wheels = list(wheels)
        if self._plotter is None:
            return
        if signature == self._wheel_signature:
            return
        self._wheel_signature = signature
        for actor in self._wheel_axes:
            self._plotter.remove_actor(actor)
        self._wheel_axes.clear()

        for wheel in wheels:
            if not wheel.enabled:
                continue
            arrow = make_slender_arrow(
                direction=wheel.axis,
                scale=1.15,
                shaft_radius=0.010,
                tip_length=0.12,
                tip_radius=0.028,
            )
            actor = self._plotter.add_mesh(arrow, color=theme.COLOR_AUXILIARY, opacity=0.75)
            actor.SetVisibility(self.btn_toggle_wheels.isChecked())
            self._wheel_axes.append(actor)
        self._update_actor_transforms(self._last_attitude)
        self._plotter.render()

    @staticmethod
    def _scaled_matrix(rotation: Rotation, scale: float = 1.0) -> np.ndarray:
        matrix = np.eye(4)
        matrix[:3, :3] = rotation.as_matrix() * scale
        return matrix

    def _cached_alignment(self) -> Rotation:
        key = tuple(float(value) for value in self.alignment)
        if key != self._alignment_key:
            self._alignment_key = key
            self._alignment_rotation = Rotation.from_euler("zyx", key, degrees=True)
        return self._alignment_rotation

    def _cached_boresight_alignment(self) -> Rotation:
        if self.boresight_axis != self._boresight_key:
            axis = {
                "+X": (1, 0, 0),
                "-X": (-1, 0, 0),
                "+Y": (0, 1, 0),
                "-Y": (0, -1, 0),
                "+Z": (0, 0, 1),
                "-Z": (0, 0, -1),
            }[self.boresight_axis]
            self._boresight_alignment = Rotation.align_vectors([axis], [(0, 0, 1)])[0]
            self._boresight_key = self.boresight_axis
        return self._boresight_alignment

    def _update_actor_transforms(self, rotation: Rotation) -> None:
        """Update existing actor matrices without reallocating mesh data."""
        self._last_attitude = rotation
        model_rotation = rotation * self._cached_alignment()
        if self._actor is not None:
            self._actor.user_matrix = self._scaled_matrix(model_rotation)
        attached = self._scaled_matrix(rotation, self.vector_scale)
        for actor in (*self._body_axes, *self._wheel_axes):
            actor.user_matrix = attached
        if self._boresight_actor is not None:
            boresight = rotation * self._cached_boresight_alignment()
            self._boresight_actor.user_matrix = self._scaled_matrix(boresight, self.vector_scale)
        reference_scale = self._scaled_matrix(Rotation.identity(), self.vector_scale)
        if self._nadir_actor is not None:
            self._nadir_actor.user_matrix = reference_scale
        for actor in self._vvlh_axes:
            actor.user_matrix = reference_scale

    def set_time(self, time_s: float) -> None:
        if self.solution is None:
            return
        t = float(np.clip(time_s, self.solution.time_s[0], self.solution.time_s[-1]))
        self.current_time_s = t
        rotation = self._slerp(t)
        if self.mission_solution is not None and self.mission_solution.orbit is not None:
            index = int(
                np.clip(
                    np.searchsorted(self.mission_solution.time_s, t),
                    0,
                    len(self.mission_solution.time_s) - 1,
                )
            )
            self._update_mission_frame(index)
            if self._plotter is not None:
                self._plotter.render()
        elif self._actor is not None:
            self._update_actor_transforms(rotation)
            self._plotter.render()
        i = int(np.clip(np.searchsorted(self.solution.time_s, t), 0, len(self.solution.time_s) - 1))
        w = self.solution.body_rate_deg_s[i]
        a = self.solution.body_accel_deg_s2[i]
        self.overlay.setText(
            f"t = {t:7.2f} s | R = {self.solution.roll_deg[i]:+7.2f}°  "
            f"P = {self.solution.pitch_deg[i]:+7.2f}°  Y = {self.solution.yaw_deg[i]:+7.2f}°\n"
            f"p/q/r = [{w[0]:+6.2f}, {w[1]:+6.2f}, {w[2]:+6.2f}] deg/s | "
            f"|ω| = {np.linalg.norm(w):6.2f} deg/s | |α| = {np.linalg.norm(a):6.2f} deg/s²"
        )

    def toggle_body_axes(self) -> None:
        for actor in self._body_axes:
            actor.SetVisibility(not actor.GetVisibility())
        if self._plotter is not None:
            self._plotter.render()

    def toggle_reference_axes(self) -> None:
        if self._ref_axes is not None:
            self._ref_axes.SetVisibility(not self._ref_axes.GetVisibility())
            self._plotter.render()

    def toggle_boresight(self) -> None:
        if self._boresight_actor is not None:
            self._boresight_actor.SetVisibility(not self._boresight_actor.GetVisibility())
            self._plotter.render()

    def toggle_wheel_axes(self) -> None:
        for actor in self._wheel_axes:
            actor.SetVisibility(not actor.GetVisibility())
        if self._plotter is not None:
            self._plotter.render()

    def toggle_grid(self) -> None:
        if self._plotter is None:
            return
        self._grid_visible = not self._grid_visible
        if self._grid_visible:
            self._plotter.show_grid(color=theme.SURFACE_2)
        else:
            self._plotter.remove_bounds_axes()
        self._plotter.render()

    def toggle_vvlh_axes(self) -> None:
        for actor in self._vvlh_axes:
            actor.SetVisibility(not actor.GetVisibility())
        if self._plotter is not None:
            self._plotter.render()

    def toggle_nadir(self) -> None:
        if self._nadir_actor is not None:
            self._nadir_actor.SetVisibility(not self._nadir_actor.GetVisibility())
            if self._plotter is not None:
                self._plotter.render()

    def closeEvent(self, event):
        if self._plotter is not None:
            self._plotter.close()
        super().closeEvent(event)


# Public v4 name; the legacy name remains stable for integrations and project files.
MissionViewer3D = AttitudeViewer
