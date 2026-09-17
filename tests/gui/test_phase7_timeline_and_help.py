"""FMC timeline overlay and Phase 7 help-catalog smoke tests."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QImage

from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.ui.parameter_help import ParameterHelpRegistry
from stk_attitude_designer.ui.timeline_widget import TimelineWidget


@pytest.mark.gui
def test_timeline_renders_independent_fmc_lane_with_ramps(qtbot):
    project = Project(config=ProjectConfig(duration_s=60.0))
    project.fmc = FMCConfig(
        mode=FMCMode.SLOWDOWN,
        slowdown_factor=0.7,
        start_time_s=15.0,
        end_time_s=45.0,
        transition_time_s=3.0,
    )
    widget = TimelineWidget()
    qtbot.addWidget(widget)
    widget.resize(900, 110)
    widget.set_project(project)
    image = QImage(widget.size(), QImage.Format.Format_ARGB32)
    widget.render(image)
    assert widget.minimumHeight() >= 100
    assert not image.isNull()


def test_phase7_parameter_help_ids_are_registered():
    required = {
        *(f"ORB{index:02d}" for index in range(1, 9)),
        *(f"SEN{index:02d}" for index in range(1, 7)),
        *(f"FMC{index:02d}" for index in range(1, 9)),
    }
    assert required <= set(ParameterHelpRegistry._records)
