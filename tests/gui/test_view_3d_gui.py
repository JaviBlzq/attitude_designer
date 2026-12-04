"""Headless contracts for the Phase 7 native 3D mission view."""

from __future__ import annotations

import os
from datetime import datetime, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.maneuvers import HoldManeuver
from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
)
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.pipeline import solve_mission
from stk_attitude_designer.viewer import MissionViewer3D


class _Actor:
    def __init__(self):
        self.matrix = None
        self.visible = True

    def SetUserMatrix(self, matrix):
        self.matrix = matrix

    def SetVisibility(self, visible):
        self.visible = bool(visible)


class _Property:
    def SetColor(self, *_color):
        pass


class _MissionActor(_Actor):
    def GetProperty(self):
        return _Property()


class _PolyData:
    def __init__(self, count):
        self.points = np.zeros((count, 3))

    def Modified(self):
        pass


class _Plotter:
    def __init__(self):
        self.camera_position = None
        self.render_count = 0

    def render(self):
        self.render_count += 1

    def close(self):
        pass


def _mission_solution():
    duration = 2.0
    project = Project(
        config=ProjectConfig(duration_s=duration, calculation_dt_s=1.0),
        maneuvers=[HoldManeuver("Nadir", duration_s=duration)],
        orbit=OrbitDefinition(
            OrbitType.KEPLERIAN,
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            keplerian=KeplerianOrbitDefinition(),
        ),
        sensor=SensorDefinition(),
        fmc=FMCConfig(
            mode=FMCMode.OFF,
            start_time_s=0.0,
            end_time_s=duration,
            transition_time_s=1.0,
        ),
        mission_geometry=MissionGeometryConfig(True),
    )
    return solve_mission(project)


@pytest.mark.gui
def test_view_3d_exposes_six_camera_presets_and_layer_defaults(qtbot):
    viewer = MissionViewer3D()
    qtbot.addWidget(viewer)
    labels = {
        viewer.btn_iso.text(),
        viewer.btn_follow.text(),
        viewer.btn_vel.text(),
        viewer.btn_nadir.text(),
        viewer.btn_payload.text(),
        viewer.btn_reset.text(),
    }
    assert labels == {
        "Earth Overview",
        "Follow Satellite",
        "Orbit Plane",
        "Nadir",
        "Payload View",
        "Spacecraft Close-up",
    }
    assert all(button.isChecked() for button in viewer.layer_buttons.values())
    assert not viewer.btn_toggle_body.isChecked()
    assert not viewer.btn_toggle_vvlh.isChecked()
    assert not viewer.btn_toggle_wheels.isChecked()


@pytest.mark.gui
def test_view_3d_pose_uses_vtk_user_matrix_and_layer_visibility(qtbot):
    viewer = MissionViewer3D()
    qtbot.addWidget(viewer)
    actor = _Actor()
    viewer._set_actor_matrix(actor, np.eye(3), np.array([1.0, 2.0, 3.0]))
    assert actor.matrix is not None
    assert actor.matrix.GetElement(0, 3) == pytest.approx(1.0)
    assert actor.matrix.GetElement(1, 3) == pytest.approx(2.0)
    assert actor.matrix.GetElement(2, 3) == pytest.approx(3.0)
    viewer._orbit_actor = actor
    viewer.set_layer_visible("Orbit", False)
    assert not actor.visible


@pytest.mark.gui
def test_mission_viewer_never_mutates_read_only_solution_arrays(qtbot, monkeypatch):
    solution = _mission_solution()
    solution.orbit.r_ecef_m.setflags(write=False)
    solution.orbit.v_ecef_m_s.setflags(write=False)
    solution.mission_geometry.footprint_center_ecef_m.setflags(write=False)
    assert not solution.orbit.v_ecef_m_s.flags.writeable

    viewer = MissionViewer3D()
    qtbot.addWidget(viewer)
    plotter = _Plotter()
    viewer._plotter = plotter
    monkeypatch.setattr(viewer, "_build_mission_scene", lambda: None)

    # set_solution immediately updates the first mission frame and camera.
    viewer.set_solution(solution)
    viewer._actor = _Actor()
    viewer.frustum_polydata = _PolyData(5)
    viewer.footprint_polydata = _PolyData(4)
    viewer._frustum_actor = _MissionActor()
    viewer._footprint_actor = _MissionActor()
    viewer.set_time(1.0)
    assert viewer._actor.matrix is not None
    assert np.any(viewer.footprint_polydata.points)

    for camera in (
        "earth_overview",
        "follow_satellite",
        "orbit_plane",
        "nadir",
        "payload",
        "spacecraft_closeup",
    ):
        viewer.camera_mode = camera
        viewer._update_mission_camera(1.0)
        assert plotter.camera_position is not None
