"""Phase 7 presentation-boundary and offline map regressions."""

from __future__ import annotations

import os
from datetime import datetime, timezone

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.mission import MissionRequestContext
from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
)
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition
from stk_attitude_designer.pipeline import solve_mission
from stk_attitude_designer.ui.map_2d_widget import (
    GroundTrackMapWidget,
    split_polygon_at_antimeridian,
    split_track_at_antimeridian,
)
from stk_attitude_designer.ui.mission_presentation import MissionPresentationModel


def mission_solution():
    project = Project(config=ProjectConfig(duration_s=8.0, calculation_dt_s=0.5))
    project.mission_geometry = MissionGeometryConfig(True)
    project.orbit = OrbitDefinition(
        OrbitType.KEPLERIAN,
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        keplerian=KeplerianOrbitDefinition(),
    )
    project.sensor = SensorDefinition()
    project.fmc = FMCConfig(
        enabled=True,
        mode=FMCMode.SLOWDOWN,
        slowdown_factor=0.7,
        start_time_s=1.0,
        end_time_s=7.0,
        transition_time_s=1.0,
    )
    return solve_mission(project, MissionRequestContext("rev-7", "request-3"))


def test_presentation_formats_pipeline_values_and_revision_identity():
    solution = mission_solution()
    assert not solution.orbit.r_ecef_m.flags.writeable
    assert not solution.mission_geometry.footprint_center_ecef_m.flags.writeable
    model = MissionPresentationModel(solution)
    assert model.nominal_ground_speed_str.endswith("km/s")
    assert model.desired_ground_speed_str.endswith("km/s")
    assert model.slowdown_requested_str == "70.0%"
    assert model.swath_width_str.endswith("km")
    assert MissionPresentationModel.accepts(solution, "rev-7", "request-3")
    assert not MissionPresentationModel.accepts(solution, "rev-stale", "request-3")


def test_antimeridian_track_is_split_without_cross_map_streak():
    parts = split_track_at_antimeridian(
        np.array([10.0, 11.0, 12.0]), np.array([179.5, -179.5, -178.0])
    )
    assert len(parts) == 2
    assert all(np.max(np.abs(np.diff(longitude))) <= 180.0 for _, longitude in parts)
    assert parts[0][1][-1] == pytest.approx(180.0)
    assert parts[1][1][0] == pytest.approx(-180.0)


def test_antimeridian_footprint_is_clipped_to_map_bounds():
    polygons = split_polygon_at_antimeridian(
        np.array([[5.0, 179.0], [6.0, -179.0], [4.0, -178.0], [3.0, 178.0]])
    )
    assert len(polygons) == 2
    assert all(np.all(np.abs(polygon[:, 0]) <= 180.0) for polygon in polygons)


@pytest.mark.gui
def test_map_loads_packaged_coastlines_and_updates_from_shared_solution(qtbot):
    widget = GroundTrackMapWidget()
    qtbot.addWidget(widget)
    assert widget.coastline_path().is_file()
    assert widget.coastline_segments
    solution = mission_solution()
    solution.orbit.lat_deg.setflags(write=False)
    solution.orbit.lon_deg.setflags(write=False)
    for footprint in solution.mission_geometry.footprints:
        footprint.boundary_lat_lon_deg.setflags(write=False)
    widget.set_solution(solution)
    widget.set_time(4.0)
    assert widget.current_index > 0
    assert len(widget.past_collection.get_segments()) >= 1
    assert len(widget.footprint_collection.get_paths()) >= 1
