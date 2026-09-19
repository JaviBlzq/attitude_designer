"""Acceptance scenario 2: roll scan with 70% FMC slowdown."""

from __future__ import annotations

import numpy as np
from scipy.spatial.transform import Rotation

from stk_attitude_designer.domain.fmc import GeometryFeasibility


def test_scenario_2_geometry_and_kinematics(slowdown_case):
    _, mission = slowdown_case
    settled = (mission.time_s >= 18.0) & (mission.time_s <= 42.0)
    euler = Rotation.from_matrix(mission.final_attitude.body_to_vvlh.copy()).as_euler(
        "zyx", degrees=True
    )
    pitch_rate_deg_s = np.rad2deg(mission.final_attitude.body_rate_rad_s[settled, 1])
    fmc_pitch_accel = (
        mission.fmc.body_accel_rad_s2[:, 1] - mission.fmc.nominal_body_accel_rad_s2[:, 1]
    )
    assert 2080.0 <= mission.summary_metrics["achieved_along_speed_m_s"] <= 2130.0
    assert 5.95 <= np.max(np.abs(euler[:, 2])) <= 6.05
    assert -0.560 <= np.mean(pitch_rate_deg_s) <= -0.525
    assert np.max(np.abs(fmc_pitch_accel)) <= 0.0075


def test_scenario_2_total_wheel_gate_exposes_specification_conflict(slowdown_case):
    """The approved input set is physically saturated; the gate must not claim PASS.

    A ±6 degree, 0.1 Hz sinusoid has 2.37 deg/s² peak roll acceleration.
    With Ix=4 kg m² this alone requires about 0.165 N m body torque, before
    allocation to 50 mN m wheels.  This is the documented Phase 8 blocker.
    """
    _, mission = slowdown_case
    peak_wheel = float(np.max(np.abs(mission.adcs.wheel_torque_Nm)))
    assert mission.summary_metrics["peak_body_torque_Nm"] > 0.16
    assert peak_wheel > 0.050
    assert mission.summary_metrics["worst_rw_torque_usage"] > 1.0
    assert mission.adcs_status == GeometryFeasibility.FAIL
    assert mission.summary_metrics["limiting_constraint"]["category"] == "RW Torque"
