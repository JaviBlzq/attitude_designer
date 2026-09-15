import numpy as np
import pytest

from stk_attitude_designer.profiles import (
    BangBangProfile,
    BangCoastBangProfile,
    HalfCosineProfile,
    QuinticProfile,
    SCurveProfile,
    SinusoidalProfile,
    TriangleProfile,
)


def test_triangle_bounds_period_rate_and_events():
    p = TriangleProfile(-2, 4, 8)
    t = np.linspace(0, 8, 9)
    s = p.evaluate(t)
    assert s.angle_deg.min() == -2 and s.angle_deg.max() == 4
    assert s.angle_deg[0] == s.angle_deg[-1]
    assert set(np.unique(s.rate_deg_s)) == {-1.5, 1.5}
    assert 4 in s.discontinuities_s
    np.testing.assert_array_equal(s.accel_deg_s2, 0)


def test_sinusoid_analytical_derivatives():
    p = SinusoidalProfile(-3, 5, 10, -90)
    t = np.array([0, 2.5, 5.0])
    s = p.evaluate(t)
    np.testing.assert_allclose(s.angle_deg, [-3, 1, 5], atol=1e-12)
    assert s.rate_deg_s[1] == pytest.approx(4 * 2 * np.pi / 10)
    assert s.accel_deg_s2[0] > 0 and abs(s.rate_deg_s[0]) < 1e-12
    leg = HalfCosineProfile(-3, 5, 5)
    ls = leg.evaluate(np.array([0, 2.5, 5]))
    np.testing.assert_allclose(ls.angle_deg, [-3, 1, 5])
    np.testing.assert_allclose(ls.rate_deg_s[[0, -1]], 0, atol=1e-12)


def test_bang_bang_short_move_endpoints_and_limits():
    p = BangBangProfile(2, -3, 0.5)
    t = np.linspace(0, p.duration_s, 1001)
    s = p.evaluate(t)
    assert s.angle_deg[0] == pytest.approx(2)
    assert s.angle_deg[-1] == pytest.approx(-3)
    assert s.rate_deg_s[0] == 0 and s.rate_deg_s[-1] == 0
    assert np.max(np.abs(s.accel_deg_s2)) <= 0.5 + 1e-12


def test_bcb_large_and_critical_regimes():
    p = BangCoastBangProfile(0, 20, 2, 1)
    assert p.reaches_max_rate
    s = p.evaluate(np.linspace(0, p.duration_s, 2001))
    assert s.angle_deg[-1] == pytest.approx(20)
    assert s.rate_deg_s[-1] == 0
    assert np.max(s.rate_deg_s) == pytest.approx(2, rel=1e-3)
    critical = BangCoastBangProfile(0, 4, 2, 1)
    assert critical.reaches_max_rate
    assert critical.phase_times[1] == pytest.approx(0)


@pytest.mark.parametrize("distance", [0.001, 1.0, 10.0, 100.0, -10.0])
def test_scurve_all_regimes_and_sign(distance):
    p = SCurveProfile(0, distance, 3, 2, 4)
    t = np.linspace(0, p.duration_s, 10001)
    s = p.evaluate(t)
    assert s.angle_deg[0] == pytest.approx(0, abs=1e-10)
    assert s.angle_deg[-1] == pytest.approx(distance, abs=1e-8)
    assert s.rate_deg_s[[0, -1]] == pytest.approx([0, 0], abs=1e-8)
    assert s.accel_deg_s2[[0, -1]] == pytest.approx([0, 0], abs=1e-8)
    assert np.max(np.abs(s.rate_deg_s)) <= 3 + 1e-8
    assert np.max(np.abs(s.accel_deg_s2)) <= 2 + 1e-8
    assert np.max(np.abs(s.jerk_deg_s3)) <= 4 + 1e-8


def test_scurve_phase_regimes():
    short = SCurveProfile(0, 0.01, 100, 10, 1)
    assert short.phase_durations[1] == 0 and short.phase_durations[3] == 0
    middle = SCurveProfile(0, 20, 100, 2, 4)
    assert middle.phase_durations[1] > 0 and middle.phase_durations[3] == 0
    large = SCurveProfile(0, 100, 3, 2, 4)
    assert all(x > 0 for x in large.phase_durations)


def test_quintic_boundary_conditions_and_constraints():
    p = QuinticProfile(4, -9, 7)
    s = p.evaluate(np.array([0.0, 7.0]))
    np.testing.assert_allclose(s.angle_deg, [4, -9])
    np.testing.assert_allclose(s.rate_deg_s, 0)
    np.testing.assert_allclose(s.accel_deg_s2, 0, atol=1e-12)
    c = QuinticProfile.constraints_driven(0, 50, 2, 0.5)
    ss = c.evaluate(np.linspace(0, c.duration_s, 10001))
    assert np.max(abs(ss.rate_deg_s)) <= 2 + 1e-6
    assert np.max(abs(ss.accel_deg_s2)) <= 0.5 + 1e-6
