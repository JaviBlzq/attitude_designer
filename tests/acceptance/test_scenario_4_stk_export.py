"""Acceptance scenario 4: STK 13 programmed/final export integrity."""

from __future__ import annotations

import numpy as np

from stk_attitude_designer.stk import (
    read_attitude_file,
    write_attitude_file,
    write_mission_attitude_file,
)


def test_scenario_4_programmed_and_final_stk_exports(tmp_path, slowdown_case):
    project, mission = slowdown_case
    programmed = write_attitude_file(
        tmp_path / "scenario_2_programmed.a", project.config, mission.programmed_attitude
    )
    final = write_mission_attitude_file(
        tmp_path / "scenario_2_final.a", project.config, mission
    )
    for report in (programmed, final):
        headers, data = read_attitude_file(report.path)
        assert report.path.read_text(encoding="ascii").startswith("stk.v.13.0\n")
        assert headers["CoordinateAxes"] == "AWB VVLH"
        assert np.all(np.diff(data[:, 0]) > 0)
        np.testing.assert_allclose(np.diff(data[:, 0]), 0.1, atol=1e-12, rtol=0)
        assert np.max(np.abs(np.linalg.norm(data[:, 1:], axis=1) - 1.0)) < 1e-6
    _, programmed_data = read_attitude_file(programmed.path)
    _, final_data = read_attitude_file(final.path)
    assert not np.allclose(programmed_data[:, 1:], final_data[:, 1:])
