import numpy as np

from stk_attitude_designer.domain.maneuvers import (
    Axis,
    ProfileKind,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.domain.solution import EventType, Severity
from stk_attitude_designer.engine.timeline import build_time_array, generate_solution


def scan(name, axis, start=0):
    return ScanManeuver(
        name,
        start_time_s=start,
        axis=axis,
        min_angle_deg=-2,
        max_angle_deg=2,
        duration_s=10,
        cycles=1,
        profile=ProfileKind.SINUSOIDAL,
        period_s=10,
    )


def test_timeline_endpoint_and_boundaries():
    t = build_time_array(1, 0.3, [0.55])
    np.testing.assert_allclose(t, [0, 0.3, 0.55, 0.6, 0.9, 1])


def test_combination_two_and_three_axes():
    p = Project(
        ProjectConfig(duration_s=10, calculation_dt_s=0.1),
        maneuvers=[scan("r", Axis.ROLL), scan("p", Axis.PITCH), scan("y", Axis.YAW)],
    )
    s = generate_solution(p)
    assert not s.has_errors
    assert np.any(s.roll_deg)
    assert np.any(s.pitch_deg)
    assert np.any(s.yaw_deg)
    assert np.allclose(np.linalg.norm(s.quaternion_stk, axis=1), 1)


def test_same_axis_overlap_is_error():
    p = Project(
        ProjectConfig(duration_s=15, calculation_dt_s=0.1),
        maneuvers=[scan("a", Axis.ROLL), scan("b", Axis.ROLL, 5)],
    )
    s = generate_solution(p)
    assert s.has_errors
    assert any(
        v.severity == Severity.ERROR and "overlap" in v.message for v in s.constraint_violations
    )


def test_ideal_triangle_warning_and_structured_event():
    m = scan("triangle", Axis.ROLL)
    m.profile = ProfileKind.TRIANGLE
    s = generate_solution(
        Project(ProjectConfig(duration_s=10, calculation_dt_s=0.1), maneuvers=[m])
    )
    assert not s.has_errors
    assert any(e.type == EventType.IDEAL_DISCONTINUITY for e in s.events)
    # No misleading sampled acceleration spike is generated for the command.
    np.testing.assert_allclose(s.ypr_accel_deg_s2[:, 0], 0)


def test_constraint_slew_endpoint_is_sampled_and_target_persists():
    slew = SlewManeuver(
        "slew",
        start_time_s=1.03,
        target_roll_deg=12,
        axes=["Roll"],
        profile=ProfileKind.S_CURVE,
    )
    solution = generate_solution(
        Project(ProjectConfig(duration_s=30, calculation_dt_s=0.7), maneuvers=[slew])
    )
    end = next(e.time_s for e in solution.events if e.type == EventType.MANEUVER_END)
    assert np.any(np.isclose(solution.time_s, end, atol=1e-11))
    np.testing.assert_allclose(solution.roll_deg[solution.time_s >= end], 12, atol=1e-10)


def test_case_1_linear_roll_slew():
    # Linear Roll slew 0 -> 30 deg in 30 s -> rate = 1 deg/s
    slew = SlewManeuver(
        "Linear 30s",
        start_time_s=0.0,
        target_roll_deg=30.0,
        axes=["Roll"],
        profile=ProfileKind.LINEAR,
        timing_mode=TimingMode.DURATION,
        duration_s=30.0,
    )
    p = Project(ProjectConfig(duration_s=40.0, calculation_dt_s=0.5), maneuvers=[slew])
    s = generate_solution(p)
    during = (s.time_s >= 0) & (s.time_s < 30.0)
    np.testing.assert_allclose(s.ypr_rate_deg_s[during, 0], 1.0, atol=1e-10)
    np.testing.assert_allclose(s.roll_deg[s.time_s >= 30.0], 30.0, atol=1e-10)


def test_case_2_ideal_pendulum():
    import pytest

    from stk_attitude_designer.domain.maneuvers import DefineBy, InitialPosition, RepeatMode
    from stk_attitude_designer.engine.timeline import scan_computed_period

    scan_m = ScanManeuver(
        "Pendulum",
        axis=Axis.ROLL,
        min_angle_deg=-30.0,
        max_angle_deg=30.0,
        profile=ProfileKind.TRIANGLE,
        define_by=DefineBy.RATE,
        max_rate_deg_s=1.0,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        initial_position=InitialPosition.MINIMUM,
    )
    leg_dur, period = scan_computed_period(scan_m)
    assert leg_dur == 60.0
    assert period == 120.0

    p = Project(ProjectConfig(duration_s=240.0, calculation_dt_s=1.0), maneuvers=[scan_m])
    s = generate_solution(p)
    idx_0 = np.argmin(np.abs(s.time_s - 0))
    idx_60 = np.argmin(np.abs(s.time_s - 60))
    idx_120 = np.argmin(np.abs(s.time_s - 120))
    idx_180 = np.argmin(np.abs(s.time_s - 180))
    idx_240 = np.argmin(np.abs(s.time_s - 240))
    assert s.roll_deg[idx_0] == pytest.approx(-30.0, abs=1e-5)
    assert s.roll_deg[idx_60] == pytest.approx(30.0, abs=1e-5)
    assert s.roll_deg[idx_120] == pytest.approx(-30.0, abs=1e-5)
    assert s.roll_deg[idx_180] == pytest.approx(30.0, abs=1e-5)
    assert s.roll_deg[idx_240] == pytest.approx(-30.0, abs=1e-5)


def test_case_3_sinusoid_analytical_peaks():
    import pytest

    from stk_attitude_designer.domain.maneuvers import DefineBy, InitialPosition, RepeatMode

    scan_m = ScanManeuver(
        "Sinusoid",
        axis=Axis.ROLL,
        min_angle_deg=-30.0,
        max_angle_deg=30.0,
        period_s=120.0,
        profile=ProfileKind.SINUSOIDAL,
        define_by=DefineBy.PERIOD,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        initial_position=InitialPosition.CENTER,
    )
    p = Project(ProjectConfig(duration_s=120.0, calculation_dt_s=0.1), maneuvers=[scan_m])
    s = generate_solution(p)
    expected_peak_rate = 30.0 * 2 * np.pi / 120.0
    expected_peak_accel = 30.0 * (2 * np.pi / 120.0) ** 2
    assert np.max(np.abs(s.ypr_rate_deg_s[:, 0])) == pytest.approx(expected_peak_rate, rel=1e-4)
    assert np.max(np.abs(s.ypr_accel_deg_s2[:, 0])) == pytest.approx(expected_peak_accel, rel=1e-4)


def test_case_4_bcb_slew_durations():
    from stk_attitude_designer.profiles import BangCoastBangProfile

    profile = BangCoastBangProfile(0, 20, 2.0, 1.0)
    ta, tc, td = profile.phase_times
    assert ta == 2.0
    assert tc == 8.0
    assert td == 2.0
    assert profile.duration_s == 12.0


def test_case_5_entire_simulation_orbit():
    import pytest

    from stk_attitude_designer.domain.maneuvers import DefineBy, InitialPosition, RepeatMode

    scan_m = ScanManeuver(
        "Orbit Pendulum",
        axis=Axis.ROLL,
        min_angle_deg=-30.0,
        max_angle_deg=30.0,
        profile=ProfileKind.TRIANGLE,
        define_by=DefineBy.RATE,
        max_rate_deg_s=1.0,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        initial_position=InitialPosition.MINIMUM,
    )
    p = Project(ProjectConfig(duration_s=5700.0, calculation_dt_s=5.0), maneuvers=[scan_m])
    s = generate_solution(p)
    assert s.time_s[-1] == 5700.0
    assert s.roll_deg[-1] == pytest.approx(30.0, abs=1e-4)
    assert not s.has_errors


def test_case_6_center_start_partial_leg():
    import pytest

    from stk_attitude_designer.domain.maneuvers import DefineBy, InitialPosition, RepeatMode

    scan_m = ScanManeuver(
        "Center Start",
        axis=Axis.ROLL,
        min_angle_deg=-30.0,
        max_angle_deg=30.0,
        profile=ProfileKind.TRIANGLE,
        define_by=DefineBy.RATE,
        max_rate_deg_s=1.0,
        repeat_mode=RepeatMode.ENTIRE_SIMULATION,
        initial_position=InitialPosition.CENTER,
        initial_direction=1,
    )
    p = Project(ProjectConfig(duration_s=120.0, calculation_dt_s=0.5), maneuvers=[scan_m])
    s = generate_solution(p)
    idx_0 = np.argmin(np.abs(s.time_s - 0))
    idx_30 = np.argmin(np.abs(s.time_s - 30))
    idx_90 = np.argmin(np.abs(s.time_s - 90))
    idx_120 = np.argmin(np.abs(s.time_s - 120))
    assert s.roll_deg[idx_0] == pytest.approx(0.0, abs=1e-5)
    assert s.roll_deg[idx_30] == pytest.approx(30.0, abs=1e-5)
    assert s.roll_deg[idx_90] == pytest.approx(-30.0, abs=1e-5)
    assert s.roll_deg[idx_120] == pytest.approx(0.0, abs=1e-5)


def test_cycles_repeat_mode():
    import pytest

    from stk_attitude_designer.domain.maneuvers import DefineBy, InitialPosition, RepeatMode

    scan_m = ScanManeuver(
        "Cycles Scan",
        axis=Axis.ROLL,
        min_angle_deg=-10.0,
        max_angle_deg=10.0,
        profile=ProfileKind.TRIANGLE,
        define_by=DefineBy.RATE,
        max_rate_deg_s=1.0,  # 20 deg per half cycle -> 20s half cycle, 40s period
        repeat_mode=RepeatMode.CYCLES,
        cycles=2.0,  # 80s total
        initial_position=InitialPosition.MINIMUM,
    )
    p = Project(ProjectConfig(duration_s=120.0, calculation_dt_s=1.0), maneuvers=[scan_m])
    s = generate_solution(p)
    # After 80s, scan completes and holds
    assert s.roll_deg[80] == pytest.approx(-10.0, abs=1e-4)
    # Rate at t > 80s should be 0
    np.testing.assert_allclose(s.ypr_rate_deg_s[s.time_s > 80.0, 0], 0.0, atol=1e-10)


def test_dwell_reversal():
    from stk_attitude_designer.domain.maneuvers import DefineBy, InitialPosition, RepeatMode

    scan_m = ScanManeuver(
        "Dwell Scan",
        axis=Axis.ROLL,
        min_angle_deg=-10.0,
        max_angle_deg=10.0,
        profile=ProfileKind.TRIANGLE,
        define_by=DefineBy.RATE,
        max_rate_deg_s=1.0,  # 20s travel
        dwell_at_min_s=5.0,  # 5s dwell at each peak
        dwell_at_max_s=5.0,
        repeat_mode=RepeatMode.CYCLES,
        cycles=1.0,  # 20 + 5 + 20 + 5 = 50s total
        initial_position=InitialPosition.MINIMUM,
    )
    p = Project(ProjectConfig(duration_s=60.0, calculation_dt_s=0.5), maneuvers=[scan_m])
    s = generate_solution(p)
    # At t=20s to < 25s, it should dwell at max angle +10 deg
    dwell_mask = (s.time_s >= 20.0) & (s.time_s < 24.9)
    np.testing.assert_allclose(s.roll_deg[dwell_mask], 10.0, atol=1e-4)
    np.testing.assert_allclose(s.ypr_rate_deg_s[dwell_mask, 0], 0.0, atol=1e-10)


def test_realistic_scurve_pendulum_continuity():
    from stk_attitude_designer.domain.presets import create_preset_realistic_pendulum

    scan = create_preset_realistic_pendulum()
    p = Project(ProjectConfig(duration_s=150.0, calculation_dt_s=0.1), maneuvers=[scan])
    s = generate_solution(p)
    # Must have zero error constraint violations and zero rate step discontinuities
    assert not s.has_errors
    disc = [e for e in s.events if e.type == EventType.IDEAL_DISCONTINUITY]
    assert len(disc) == 0
