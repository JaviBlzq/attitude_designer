"""v4.0 metadata warning for mutable external Custom CSV inputs."""

from __future__ import annotations

import json
import os

import pytest

from stk_attitude_designer.domain.maneuvers import CustomManeuver
from stk_attitude_designer.domain.project import Project
from stk_attitude_designer.exporters import load_project, save_project
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState


def test_saved_custom_csv_records_metadata_and_loads_without_warning(tmp_path):
    csv_path = tmp_path / "profile.csv"
    csv_path.write_text("time_s,roll_deg\n0,0\n1,1\n", encoding="utf-8")
    project = Project(maneuvers=[CustomManeuver("External", csv_path=str(csv_path))])
    path = save_project(tmp_path / "external", project)
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["maneuvers"][0]["csv_mtime_ns"] == csv_path.stat().st_mtime_ns
    assert raw["maneuvers"][0]["csv_size_bytes"] == csv_path.stat().st_size
    assert load_project(path).external_input_warnings == []


def test_modified_custom_csv_is_reported_on_load(tmp_path):
    csv_path = tmp_path / "profile.csv"
    csv_path.write_text("time_s,roll_deg\n0,0\n1,1\n", encoding="utf-8")
    path = save_project(
        tmp_path / "external",
        Project(maneuvers=[CustomManeuver("External", csv_path=str(csv_path))]),
    )
    previous = csv_path.stat().st_mtime_ns
    csv_path.write_text("time_s,roll_deg\n0,0\n1,10\n2,20\n", encoding="utf-8")
    os.utime(csv_path, ns=(previous + 1_000_000, previous + 1_000_000))
    loaded = load_project(path)
    assert len(loaded.external_input_warnings) == 1
    assert "may have changed" in loaded.external_input_warnings[0]


def test_missing_custom_csv_is_reported_on_load(tmp_path):
    csv_path = tmp_path / "profile.csv"
    csv_path.write_text("time_s,roll_deg\n0,0\n1,1\n", encoding="utf-8")
    path = save_project(
        tmp_path / "external",
        Project(maneuvers=[CustomManeuver("External", csv_path=str(csv_path))]),
    )
    csv_path.unlink()
    loaded = load_project(path)
    assert len(loaded.external_input_warnings) == 1
    assert "missing or inaccessible" in loaded.external_input_warnings[0]


@pytest.mark.gui
def test_changed_custom_csv_load_marks_gui_stale(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    csv_path = tmp_path / "profile.csv"
    csv_path.write_text("time_s,roll_deg\n0,0\n10,1\n", encoding="utf-8")
    path = save_project(
        tmp_path / "external",
        Project(maneuvers=[CustomManeuver("External", csv_path=str(csv_path))]),
    )
    previous = csv_path.stat().st_mtime_ns
    csv_path.write_text("time_s,roll_deg\n0,0\n10,2\n", encoding="utf-8")
    os.utime(csv_path, ns=(previous + 1_000_000, previous + 1_000_000))
    window = MainWindow()
    qtbot.addWidget(window)
    window._load_path(path)
    assert window.solution_state == SolutionState.NO_SOLUTION
    assert not window.export_button.isEnabled()
    assert "External CSV" in window.status_button.toolTip()
