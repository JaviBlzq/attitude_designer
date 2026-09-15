"""Embedded PyVistaQt attitude viewer consuming an AttitudeSolution with aerospace camera controls."""

from __future__ import annotations

import os
import typing

import numpy as np
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from scipy.spatial.transform import Rotation, Slerp

from ..adcs.inertia import SpacecraftGeometry
from ..domain.solution import AttitudeSolution
from ..stk.conventions import StkConventions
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
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        self.solution: typing.Optional[AttitudeSolution] = None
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

        # Bar 1: Camera Presets
        cam_bar = QHBoxLayout()
        cam_bar.setContentsMargins(4, 2, 4, 2)
        cam_bar.setSpacing(3)

        lbl_cam = QLabel("Camera:")
        lbl_cam.setStyleSheet("font-weight: 600; color: #94a3b8; font-size: 10px;")
        cam_bar.addWidget(lbl_cam)

        self.btn_iso = QPushButton("ISO")
        self.btn_nadir = QPushButton("Nadir (+Z)")
        self.btn_vel = QPushButton("Velocity (+X)")
        self.btn_norm = QPushButton("Normal (+Y)")
        self.btn_payload = QPushButton("Payload View")
        self.btn_reset = QPushButton("Reset")

        for btn in (
            self.btn_iso,
            self.btn_nadir,
            self.btn_vel,
            self.btn_norm,
            self.btn_payload,
            self.btn_reset,
        ):
            btn.setStyleSheet("padding: 2px 6px; font-size: 10px;")
            cam_bar.addWidget(btn)

        self.btn_iso.clicked.connect(lambda: self.set_camera_preset("iso"))
        self.btn_nadir.clicked.connect(lambda: self.set_camera_preset("xy"))
        self.btn_vel.clicked.connect(lambda: self.set_camera_preset("yz"))
        self.btn_norm.clicked.connect(lambda: self.set_camera_preset("xz"))
        self.btn_payload.clicked.connect(self.set_payload_view)
        self.btn_reset.clicked.connect(self.reset_camera)

        cam_bar.addStretch()
        layout.addLayout(cam_bar)

        # Bar 2: Vector Toggles & Scale Control
        vec_bar = QHBoxLayout()
        vec_bar.setContentsMargins(4, 1, 4, 1)
        vec_bar.setSpacing(3)

        lbl_vec = QLabel("Vectors:")
        lbl_vec.setStyleSheet("font-weight: 600; color: #94a3b8; font-size: 10px;")
        vec_bar.addWidget(lbl_vec)

        self.btn_toggle_body = QPushButton("Body")
        self.btn_toggle_body.setCheckable(True)
        self.btn_toggle_body.setChecked(True)
        self.btn_toggle_body.toggled.connect(self.toggle_body_axes)

        self.btn_toggle_vvlh = QPushButton("VVLH")
        self.btn_toggle_vvlh.setCheckable(True)
        self.btn_toggle_vvlh.setChecked(True)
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
        self.btn_toggle_wheels.setChecked(True)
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
        lbl_scale.setStyleSheet("color: #94a3b8; font-size: 10px;")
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

        # Telemetry HUD
        self.overlay = QLabel("No attitude solution loaded")
        self.overlay.setStyleSheet(
            "background-color: #090d16; color: #e2e8f0; padding: 5px 8px; font-family: Consolas, monospace; "
            "border: 1px solid #1e293b; border-radius: 4px; font-size: 10px;"
        )

        if os.environ.get("QT_QPA_PLATFORM", "").lower() == "offscreen":
            layout.addWidget(QLabel("3D rendering disabled by the offscreen Qt platform."), 1)
            layout.addWidget(self.overlay)
            return

        try:
            from pyvistaqt import QtInteractor

            self._plotter = QtInteractor(self)
            layout.addWidget(self._plotter.interactor, 1)
            layout.addWidget(self.overlay)

            self._plotter.set_background("#090d16")
            self._plotter.show_grid(color="#334155")
            self._ref_axes = self._plotter.add_axes(line_width=2)

            mesh, _ = load_model("", self.geometry)
            self._actor = self._plotter.add_mesh(
                mesh, color="#c9d6df", metallic=0.35, smooth_shading=True
            )

            self._rebuild_vector_actors()

            self._plotter.camera_position = "iso"
            self._plotter.reset_camera()
        except Exception as exc:  # noqa: BLE001 - graphics backend fallback boundary
            layout.insertWidget(0, QLabel(f"3D rendering unavailable in this environment\n{exc}"))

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
        self._boresight_actor = self._plotter.add_mesh(arrow_bs, color="#fbbf24", opacity=0.9)
        self._boresight_actor.SetVisibility(self.btn_toggle_boresight.isChecked())

        # 2. Nadir vector (slender cyan arrow along +Z reference)
        arrow_nadir = make_slender_arrow(direction=(0, 0, 1), scale=1.9)
        self._nadir_actor = self._plotter.add_mesh(arrow_nadir, color="#06b6d4", opacity=0.7)
        self._nadir_actor.SetVisibility(self.btn_toggle_nadir.isChecked())

        # 3. Slender Body Axes (+X: Red, +Y: Green, +Z: Blue)
        for direction, color in (
            ((1, 0, 0), "#ef4444"),
            ((0, 1, 0), "#22c55e"),
            ((0, 0, 1), "#3b82f6"),
        ):
            axis_mesh = make_slender_arrow(direction=direction, scale=1.5)
            actor = self._plotter.add_mesh(axis_mesh, color=color, opacity=0.95)
            actor.SetVisibility(self.btn_toggle_body.isChecked())
            self._body_axes.append(actor)

        # 4. VVLH Reference Triad (subtle semi-transparent triad fixed at origin)
        for direction, color in (
            ((1, 0, 0), "#fca5a5"),
            ((0, 1, 0), "#86efac"),
            ((0, 0, 1), "#7dd3fc"),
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
        try:
            self._plotter.camera_position = preset
            self._plotter.reset_camera()
            self._plotter.render()
        except Exception:  # noqa: BLE001 - optional rendering backend is non-critical
            return

    def set_payload_view(self) -> None:
        """Align camera along the boresight line of sight looking forward."""
        if self._plotter is None:
            return
        try:
            self._plotter.camera_position = [(0, 0, 4.0), (0, 0, 0), (0, 1, 0)]
            self._plotter.render()
        except Exception:  # noqa: BLE001 - optional rendering backend is non-critical
            return

    def reset_camera(self) -> None:
        if self._plotter is None:
            return
        try:
            self._plotter.camera_position = "iso"
            self._plotter.reset_camera()
            self._plotter.render()
        except Exception:  # noqa: BLE001 - optional rendering backend is non-critical
            return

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

    def set_solution(self, solution: AttitudeSolution) -> None:
        self.solution = solution
        rotations = StkConventions.from_stk_quaternions(solution.quaternion_stk)
        self._slerp = Slerp(solution.time_s, rotations)
        self.set_time(float(solution.time_s[0]))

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
            actor = self._plotter.add_mesh(arrow, color="#c084fc", opacity=0.75)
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
        if self._actor is not None:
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
            self._plotter.show_grid(color="#334155")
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
