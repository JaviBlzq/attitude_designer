"""Acceptance scenario 1: 561 km nadir mission baseline."""

from __future__ import annotations

import numpy as np
import pytest

from stk_attitude_designer.domain.fmc import GeometryFeasibility


def test_scenario_1_nominal_quantitative_metrics(nominal_case):
    _, mission = nominal_case
    summary = mission.summary_metrics
    footprints = [item for item in mission.mission_geometry.footprints if item.center]
    off_nadir = max(abs(item.center.off_nadir_deg) for item in footprints)
    assert summary["swath_width_km"] == pytest.approx(14.69, abs=0.10)
    assert summary["along_track_length_km"] == pytest.approx(4.90, abs=0.05)
    assert summary["nominal_ground_speed_m_s"] / 1000.0 == pytest.approx(7.02, abs=0.05)
    assert summary["achieved_ground_speed_m_s"] / 1000.0 == pytest.approx(7.02, abs=0.05)
    assert off_nadir < 1e-4
    assert summary["peak_body_torque_Nm"] < 1e-6
    assert mission.adcs_status == GeometryFeasibility.PASS
    assert 1.0 - summary["limiting_constraint"]["usage"] > 0.95
    assert np.max(np.abs(mission.adcs.wheel_torque_Nm)) < 1e-6
