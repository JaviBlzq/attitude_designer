from datetime import datetime, timezone

import numpy as np
import pytest

from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition
from stk_attitude_designer.geometry.wgs84 import WGS84_MU
from stk_attitude_designer.orbit import J2Propagator, KeplerianPropagator

EPOCH = datetime(2025, 1, 1, tzinfo=timezone.utc)


def test_secular_epoch_and_nodal_regression():
    elements = KeplerianOrbitDefinition(inclination_deg=45, eccentricity=0.1, semi_major_axis_m=8e6)
    model = J2Propagator(elements)
    times = np.array([0.0, 86400.0])
    result = model.propagate(times, EPOCH)
    reference = KeplerianPropagator(elements).propagate(np.array([0.0]), EPOCH)
    np.testing.assert_allclose(result.r_teme_m[0], reference.r_teme_m[0])
    np.testing.assert_allclose(result.v_teme_m_s[0], reference.v_teme_m_s[0])
    normals = np.cross(result.r_teme_m, result.v_teme_m_s)
    raan = np.unwrap(np.arctan2(normals[:, 0], -normals[:, 1]))
    assert np.rad2deg(raan[1] - raan[0]) == pytest.approx(-3.253, abs=0.001)
    assert model.secular_rates_rad_s[2] > model.mean_motion_rad_s


def test_rk45_epoch_both_directions_and_drag():
    elements = KeplerianOrbitDefinition(semi_major_axis_m=6_650_000, inclination_deg=40)
    ballistic = J2Propagator(elements, "rk45")
    drag = J2Propagator(elements, "rk45", area_to_mass_m2_kg=0.2)
    times = np.array([-600.0, 0.0, 600.0, 3600.0])
    result = ballistic.propagate(times, EPOCH)
    with_drag = drag.propagate(times, EPOCH)
    np.testing.assert_array_equal(result.r_teme_m[1], with_drag.r_teme_m[1])
    np.testing.assert_allclose(
        result.r_teme_m[0],
        ballistic.propagate(times[:1], EPOCH).r_teme_m[0],
    )

    def energy(series):
        return np.linalg.norm(series.v_teme_m_s[-1]) ** 2 / 2 - WGS84_MU / np.linalg.norm(
            series.r_teme_m[-1]
        )

    assert energy(with_drag) < energy(result)
