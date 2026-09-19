"""Acceptance scenario 5: persisted-project backward compatibility."""

from __future__ import annotations

import json

import pytest

from stk_attitude_designer.domain.maneuvers import HoldManeuver
from stk_attitude_designer.domain.project import Project
from stk_attitude_designer.exporters import load_project


@pytest.mark.parametrize("legacy_version", [1, 2, 3])
def test_scenario_5_legacy_project_migration(tmp_path, legacy_version):
    source = Project(maneuvers=[HoldManeuver("Legacy hold", duration_s=12.0)]).to_dict()
    source["version"] = legacy_version
    source.pop("schema_version", None)
    source.pop("mission_geometry", None)
    path = tmp_path / f"legacy-v{legacy_version}.attproj.json"
    path.write_text(json.dumps(source), encoding="utf-8")
    loaded = load_project(path)
    assert loaded.to_dict()["schema_version"] == "4.0.0"
    assert not loaded.mission_geometry.enabled
    assert len(loaded.maneuvers) == 1
    assert loaded.maneuvers[0].name == "Legacy hold"
    assert loaded.maneuvers[0].duration_s == 12.0
