"""Headless contracts for the Phase 7 native 3D mission view."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from stk_attitude_designer.viewer import MissionViewer3D


class _Actor:
    def __init__(self):
        self.matrix = None
        self.visible = True

    def SetUserMatrix(self, matrix):
        self.matrix = matrix

    def SetVisibility(self, visible):
        self.visible = bool(visible)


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
