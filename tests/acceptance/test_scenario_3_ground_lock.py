"""Acceptance scenario 3: fixed ECEF Ground Lock during settled dwell."""

from __future__ import annotations

import numpy as np


def test_scenario_3_ground_lock_quantitative_metrics(ground_lock_case):
    _, mission = ground_lock_case
    settled = (mission.time_s >= 12.5) & (mission.time_s <= 27.5)
    centers = mission.mission_geometry.footprint_center_ecef_m[settled]
    drift_m = float(np.max(np.linalg.norm(centers - centers[0], axis=1)))
    pitch_rate_deg_s = np.rad2deg(mission.final_attitude.body_rate_rad_s[settled, 1])
    assert drift_m < 0.10
    assert mission.summary_metrics["achieved_ground_speed_m_s"] < 0.010
    assert -0.790 <= np.median(pitch_rate_deg_s) <= -0.755
