"""Explicit A–N temporal acceptance matrix from the independent review request."""

from copy import deepcopy

import numpy as np
import pytest

from stk_attitude_designer.domain.maneuvers import (
    CustomManeuver,
    DefineBy,
    HoldManeuver,
    InitialPosition,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from stk_attitude_designer.domain.project import ProgramMode, Project, ProjectConfig
from stk_attitude_designer.engine.timeline import generate_solution


def scan(start=0, duration=120):
    return ScanManeuver(
        "scan",
        start,
        duration_s=duration,
        min_angle_deg=-30,
        max_angle_deg=30,
        period_s=120,
        repeat_mode=RepeatMode.DURATION,
    )


def slew(start, target, duration=30, axis="Roll"):
    m = SlewManeuver(
        "slew",
        start,
        duration_s=duration,
        axes=[axis],
        profile=ProfileKind.QUINTIC,
        timing_mode=TimingMode.DURATION,
    )
    setattr(m, f"target_{axis.lower()}_deg", target)
    return m


@pytest.mark.parametrize("case", list("ABCDEFGHIJKLMN"))
def test_timeline_acceptance_matrix(case, tmp_path):
    duration, invalid = 300, False
    if case == "A":
        segments = [scan(), HoldManeuver("hold", 120, duration_s=20, axes=["Roll"]), scan(140, 160)]
    elif case == "B":
        returning = scan(80, 120)
        returning.initial_position = InitialPosition.MAXIMUM
        segments = [scan(duration=60), HoldManeuver("turnaround", 60, duration_s=20), returning]
        duration = 200
    elif case in ("C", "D"):
        cut = 0.5 if case == "C" else 5
        m = scan(duration=cut)
        m.min_angle_deg, m.max_angle_deg = 0, 20
        m.profile, m.define_by = ProfileKind.S_CURVE, DefineBy.CONSTRAINTS
        m.max_rate_deg_s, m.max_accel_deg_s2, m.max_jerk_deg_s3 = 2, 1, 1
        segments = [m, HoldManeuver("invalid stop", cut, duration_s=10)]
        duration, invalid = 20, True
    elif case == "E":
        segments = [HoldManeuver("hold1", duration_s=10), HoldManeuver("hold2", 10, duration_s=10)]
    elif case == "F":
        segments = [scan(), HoldManeuver("hold", 120, duration_s=20), slew(140, 0)]
    elif case == "G":
        segments = [slew(0, -30), HoldManeuver("hold", 30, duration_s=10), scan(40, 120)]
        duration = 160
    elif case == "H":
        segments = [
            scan(),
            HoldManeuver("pitch hold", duration_s=10, axes=["Pitch"]),
            slew(10, 5, axis="Pitch"),
        ]
        duration = 120
    elif case == "I":
        segments, invalid = [scan(), scan(10, 120)], True
    elif case == "J":
        segments = [scan(), scan(140, 120)]
        duration = 260
    elif case == "K":
        segments, duration = [slew(0, 10, 10)], 30
    elif case == "L":
        segments, duration = [slew(0, 10, 30)], 15
    elif case == "M":
        m = scan()
        m.repeat_mode = RepeatMode.ENTIRE_SIMULATION
        segments, invalid = [m, HoldManeuver("conflict", 120, duration_s=10)], True
    else:
        path = tmp_path / "profile.csv"
        path.write_text("time_s,roll_deg\n0,0\n5,0\n", encoding="utf-8")
        segments = [
            CustomManeuver("CSV", csv_path=str(path), duration_s=5, axes=["Roll"]),
            HoldManeuver("hold", 5, duration_s=5),
            slew(10, 1, 10),
        ]
        duration = 20
    p = Project(
        ProjectConfig(duration_s=duration, calculation_dt_s=0.1),
        maneuvers=segments,
        program_mode=ProgramMode.SEQUENTIAL,
    )
    before = deepcopy(p.to_dict())
    s = generate_solution(p)
    assert p.to_dict() == before
    s.validate_arrays()
    assert s.has_errors == invalid
    assert s.resolved_segments
    assert s.time_s[-1] == duration
    if case in ("A", "B", "F", "G", "N"):
        h = next(m for m in segments if isinstance(m, HoldManeuver))
        mask = (s.time_s >= h.start_time_s) & (s.time_s < h.start_time_s + h.duration_s)
        assert np.ptp(s.roll_deg[mask]) < 1e-9
        assert np.max(np.abs(s.ypr_rate_deg_s[mask, 0])) < 1e-9
        assert np.max(np.abs(s.ypr_accel_deg_s2[mask, 0])) < 1e-9
    if case == "A":
        np.testing.assert_allclose(
            s.roll_deg[(s.time_s >= 140) & (s.time_s <= 260)],
            s.roll_deg[s.time_s <= 120],
            atol=1e-9,
        )
    if case == "J":
        assert np.ptp(s.roll_deg[(s.time_s >= 120) & (s.time_s <= 140)]) < 1e-9
    if case == "K":
        np.testing.assert_allclose(s.roll_deg[s.time_s >= 10], 10, atol=1e-9)
    if case == "L":
        assert s.roll_deg[-1] == pytest.approx(5)
        assert s.ypr_rate_deg_s[-1, 0] > 0
    if case == "H":
        assert np.any(np.abs(s.body_rate_deg_s - s.ypr_rate_deg_s) > 1e-3)


def test_requested_sinusoid_and_triangle_analytical_cases():
    from stk_attitude_designer.engine.timeline import _scan_sample, scan_computed_period

    m = scan()
    t = np.linspace(0, 120, 1201)
    sample, *_ = _scan_sample(m, t, 120)
    assert np.max(np.abs(sample.rate_deg_s)) == pytest.approx(np.pi / 2)
    assert np.max(np.abs(sample.accel_deg_s2)) == pytest.approx(np.pi**2 / 120)
    m.profile, m.define_by, m.max_rate_deg_s = ProfileKind.TRIANGLE, DefineBy.RATE, 1
    assert scan_computed_period(m) == pytest.approx((60, 120))
