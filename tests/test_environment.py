from datetime import datetime, timezone

import numpy as np
import pytest

from stk_attitude_designer.environment import (
    B_ecef_T,
    B_eci_T,
    SpaceEnvironmentModel,
    rho_kg_m3,
    shadow_fraction,
    sun_position_eci_m,
)
from stk_attitude_designer.geometry.frames import teme_to_ecef_matrix
from stk_attitude_designer.geometry.wgs84 import WGS84_A, WGS84_OMEGA
from stk_attitude_designer.orbit.time_utils import datetime_to_julian_split

EPOCH = datetime(2025, 3, 20, 12, tzinfo=timezone.utc)


def test_solar_ephemeris_and_occultation():
    sun = sun_position_eci_m(EPOCH)
    assert 147e9 < np.linalg.norm(sun) < 152e9
    assert sun[0] / np.linalg.norm(sun) > 0.999
    sun = np.array([150e9, 0, 0])
    radius = 7e6
    tangent = [-np.sqrt(radius**2 - WGS84_A**2), WGS84_A, 0]
    assert shadow_fraction([radius, 0, 0], sun) == 1
    assert shadow_fraction([-radius, 0, 0], sun) == 0
    assert 0.4 < shadow_fraction(tangent, sun) < 0.6
    assert 0 < shadow_fraction([-2e9, 0, 0], sun) < 1  # Annular case.


def test_magnetic_field_at_reference_pole():
    field = B_ecef_T(np.array([0, 0, 6_371_200.0]), datetime(2025, 1, 1, tzinfo=timezone.utc))
    expected = [
        1410.8 - np.sqrt(3) * 2951.1,
        -4545.4 + np.sqrt(3) * 3133.6,
        -2 * 29351.8 - 3 * 2556.6,
    ]
    np.testing.assert_allclose(field, np.array(expected) * 1e-9)


def test_environment_sample_frames_density_and_beta():
    r = np.array([WGS84_A + 400e3, 0.0, 0.0])
    v = np.array([0.0, 7600.0, 0.0])
    rotation = teme_to_ecef_matrix(*datetime_to_julian_split(EPOCH))
    sample = SpaceEnvironmentModel().evaluate(EPOCH, r, v, rotation @ r)
    np.testing.assert_allclose(sample.b_field_eci_T, B_eci_T(r, EPOCH))
    np.testing.assert_allclose(sample.b_field_ecef_T, rotation @ sample.b_field_eci_T)
    assert np.linalg.norm(sample.sun_dir_eci) == pytest.approx(1)
    assert abs(sample.beta_angle_deg) < 1
    assert sample.shadow_fraction == 1
    assert sample.air_density_kg_m3 == pytest.approx(3.725e-12, abs=1e-20)
    assert sample.v_rel_eci_m_s[1] == pytest.approx(v[1] - WGS84_OMEGA * r[0])
    assert rho_kg_m3(500) < rho_kg_m3(400) < rho_kg_m3(300)
    assert rho_kg_m3(400, 200) > rho_kg_m3(400)
