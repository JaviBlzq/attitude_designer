"""Phase 2 orbit-domain verification against analytical and Vallado references."""

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from stk_attitude_designer.domain.orbit import (
    KeplerianOrbitDefinition,
    OrbitDefinition,
    OrbitType,
    TLEOrbitDefinition,
    parse_utc,
)
from stk_attitude_designer.domain.project import Project
from stk_attitude_designer.geometry.frames import teme_to_ecef
from stk_attitude_designer.geometry.wgs84 import WGS84_A, WGS84_MU
from stk_attitude_designer.orbit import KeplerianPropagator, SGP4Propagator
from stk_attitude_designer.orbit.sgp4_propagator import (
    SGP4PropagationError,
    TLEValidationError,
)
from stk_attitude_designer.orbit.time_utils import (
    add_seconds_to_julian,
    datetime_to_julian_split,
)

VANGUARD_LINE1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
VANGUARD_LINE2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"


def vanguard():
    return SGP4Propagator(TLEOrbitDefinition(VANGUARD_LINE1, VANGUARD_LINE2, "Vanguard 1"))


def test_vallado_reference_at_epoch_and_plus_360_minutes():
    # AIAA-2006-6753 / bundled official tcppver.out values, native TEME km and km/s.
    propagator = vanguard()
    state = propagator.propagate(np.array([0.0, 360.0 * 60]), propagator.metadata.epoch_utc)
    expected_r_km = np.array(
        [
            [7022.46529266, -1400.08296755, 0.03995155],
            [-7154.03120202, -3783.17682504, -3536.19412294],
        ]
    )
    expected_v_km_s = np.array(
        [[1.893841015, 6.405893759, 4.534807250], [4.741887409, -4.151817765, -2.093935425]]
    )
    np.testing.assert_allclose(state.r_teme_m / 1000, expected_r_km, atol=1e-5, rtol=0)
    np.testing.assert_allclose(state.v_teme_m_s / 1000, expected_v_km_s, atol=1e-8, rtol=0)


def test_tle_metadata_and_wgs72_mean_motion():
    metadata = vanguard().metadata
    assert metadata.norad_catalog_id == 5
    assert metadata.epoch_utc == datetime(2000, 6, 27, 18, 50, 19, 733568, tzinfo=timezone.utc)
    assert metadata.inclination_deg == pytest.approx(34.2682)
    assert metadata.eccentricity == pytest.approx(0.1859667)
    assert metadata.raan_deg == pytest.approx(348.7242)
    assert metadata.arg_perigee_deg == pytest.approx(331.7664)
    assert metadata.mean_anomaly_deg == pytest.approx(19.3264)
    assert metadata.mean_motion_rev_day == pytest.approx(10.82419157)
    assert metadata.bstar_inverse_earth_radii == pytest.approx(2.8098e-5)


def test_tle_propagates_before_and_after_scenario_epoch_deterministically():
    propagator = vanguard()
    epoch = propagator.metadata.epoch_utc
    times = np.array([-300.0, 0.0, 300.0])
    state = propagator.propagate(times, epoch)
    assert state.datetime_utc == (epoch - timedelta(minutes=5), epoch, epoch + timedelta(minutes=5))
    np.testing.assert_allclose(
        state.r_teme_m[1],
        propagator.propagate(np.array([0.0]), epoch).r_teme_m[0],
        atol=1e-8,
        rtol=0,
    )
    assert not np.allclose(state.r_teme_m[0], state.r_teme_m[2])


@pytest.mark.parametrize(
    "line1,line2",
    [
        ("not a TLE", VANGUARD_LINE2),
        (VANGUARD_LINE1, "2 00006  bad"),
        (VANGUARD_LINE1.replace("00005", "00006"), VANGUARD_LINE2),
        (VANGUARD_LINE1.replace(" 00179.", " 00999."), VANGUARD_LINE2),
        (VANGUARD_LINE1.replace(" ", "é", 1), VANGUARD_LINE2),
    ],
)
def test_malformed_tle_is_rejected(line1, line2):
    with pytest.raises(TLEValidationError):
        SGP4Propagator(TLEOrbitDefinition(line1, line2))


def test_sgp4_error_is_structured_with_code_and_sample_time():
    class FailedSatellite:
        def sgp4_array(self, jd, fraction):
            return np.array([0, 6]), np.zeros((2, 3)), np.zeros((2, 3))

    propagator = vanguard()
    propagator._satellite = FailedSatellite()
    with pytest.raises(SGP4PropagationError) as caught:
        propagator.propagate(np.array([0.0, 10.0]), datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert caught.value.code == 6
    assert caught.value.time_s == 10.0
    assert "decayed" in str(caught.value).lower()


def test_time_handling_day_boundary_leap_year_and_split_jd():
    epoch = datetime(2024, 2, 29, 23, 59, 59, 999990, tzinfo=timezone.utc)
    state = KeplerianPropagator(KeplerianOrbitDefinition()).propagate(
        np.array([0.0, 0.000020, 86400.000020]), epoch
    )
    assert state.datetime_utc[0] == epoch
    assert state.datetime_utc[1] == datetime(2024, 3, 1, 0, 0, 0, 10, tzinfo=timezone.utc)
    assert state.datetime_utc[2] == datetime(2024, 3, 2, 0, 0, 0, 10, tzinfo=timezone.utc)
    jd, fraction = datetime_to_julian_split(state.datetime_utc[1])
    assert jd + fraction == pytest.approx(2460370.5, abs=2e-10)
    days, fractions = add_seconds_to_julian(jd, fraction, np.array([-1.0, 86401.0]))
    np.testing.assert_allclose(days + fractions, [2460370.5 - 1 / 86400, 2460370.5 + 1 + 1 / 86400])


def test_naive_datetime_and_invalid_iso_are_rejected():
    propagator = KeplerianPropagator(KeplerianOrbitDefinition())
    with pytest.raises(ValueError, match="timezone-aware"):
        propagator.propagate(np.array([0.0]), datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="Invalid"):
        parse_utc("1 Jan 2026 00:00:00")


def test_circular_equatorial_orbit_initial_state_and_period_closure():
    radius = WGS84_A + 561000.0
    elements = KeplerianOrbitDefinition(radius, 0, 0, 0, 0, 0)
    propagator = KeplerianPropagator(elements)
    epoch = datetime(2026, 1, 1, tzinfo=timezone.utc)
    state = propagator.propagate(np.array([0.0, propagator.period_s]), epoch)
    np.testing.assert_allclose(state.r_teme_m[0], [radius, 0, 0], atol=1e-9, rtol=0)
    np.testing.assert_allclose(
        state.v_teme_m_s[0], [0, np.sqrt(WGS84_MU / radius), 0], atol=1e-11, rtol=0
    )
    np.testing.assert_allclose(state.r_teme_m[-1], state.r_teme_m[0], atol=1e-8, rtol=0)
    np.testing.assert_allclose(state.v_teme_m_s[-1], state.v_teme_m_s[0], atol=1e-11, rtol=0)


def test_near_circular_orientation_is_stable_and_finite():
    epoch = datetime(2026, 1, 1, tzinfo=timezone.utc)
    elements = KeplerianOrbitDefinition(WGS84_A + 561000, 1e-12, 97.6, 120, 359.999999, 0.000001)
    state = KeplerianPropagator(elements).propagate(np.linspace(0, 100, 101), epoch)
    assert np.all(np.isfinite(state.r_teme_m))
    assert np.min(np.linalg.norm(state.r_teme_m, axis=1)) > WGS84_A


def test_eccentric_orbit_conserves_energy_and_angular_momentum():
    elements = KeplerianOrbitDefinition(15e6, 0.5, 63.4, 27, 41, 13)
    propagator = KeplerianPropagator(elements)
    times = np.linspace(0, 5 * propagator.period_s, 5001)
    state = propagator.propagate(times, datetime(2026, 1, 1, tzinfo=timezone.utc))
    radius = np.linalg.norm(state.r_teme_m, axis=1)
    speed2 = np.sum(state.v_teme_m_s**2, axis=1)
    energy = speed2 / 2 - WGS84_MU / radius
    momentum = np.cross(state.r_teme_m, state.v_teme_m_s)
    energy_error = np.max(np.abs(energy - energy[0])) / abs(energy[0])
    momentum_error = np.max(np.linalg.norm(momentum - momentum[0], axis=1)) / np.linalg.norm(
        momentum[0]
    )
    assert energy_error < 1e-12
    assert momentum_error < 1e-12
    assert radius.min() == pytest.approx(elements.semi_major_axis_m * 0.5, rel=2e-6)
    assert radius.max() == pytest.approx(elements.semi_major_axis_m * 1.5, rel=2e-6)


def test_ecef_geodetic_ground_track_and_local_frames_share_timebase():
    epoch = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    state = KeplerianPropagator(
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0)
    ).propagate(np.arange(0.0, 600.1, 10), epoch)
    assert len(state.time_s) == len(state.datetime_utc) == len(state.lat_deg)
    assert np.all((-90 <= state.lat_deg) & (state.lat_deg <= 90))
    assert np.all((-180 <= state.lon_deg) & (state.lon_deg < 180))
    assert np.ptp(state.lon_unwrapped_deg) < 180
    np.testing.assert_allclose(state.alt_m, 561000, atol=22000, rtol=0)
    identity = state.r_ecef_to_vvlh @ np.swapaxes(state.r_ecef_to_vvlh, 1, 2)
    np.testing.assert_allclose(
        identity, np.broadcast_to(np.eye(3), identity.shape), atol=1e-14, rtol=0
    )
    np.testing.assert_allclose(np.linalg.det(state.r_ecef_to_vvlh), 1, atol=1e-14, rtol=0)
    jd, fraction = datetime_to_julian_split(epoch)
    expected = teme_to_ecef(state.r_teme_m[0], state.v_teme_m_s[0], jd, fraction)
    np.testing.assert_allclose(state.r_ecef_m[0], expected[0], atol=1e-9, rtol=0)
    np.testing.assert_allclose(state.v_ecef_m_s[0], expected[1], atol=1e-12, rtol=0)


@pytest.mark.parametrize(
    "elements",
    [
        KeplerianOrbitDefinition(WGS84_A + 561000, 0, 0, 0, 0, 0),
        KeplerianOrbitDefinition(15e6, 0.5, 63, 120, 30, 15),
    ],
)
def test_orbit_definition_project_persistence(elements):
    definition = OrbitDefinition(
        OrbitType.KEPLERIAN, datetime(2026, 1, 1, tzinfo=timezone.utc), keplerian=elements
    )
    restored = Project.from_dict(Project(orbit=definition).to_dict())
    assert restored.orbit == definition
    assert restored.orbit.epoch_utc.tzinfo == timezone.utc


def test_tle_project_persistence_and_legacy_geometry_disabled():
    definition = OrbitDefinition(
        OrbitType.TLE,
        datetime(2000, 6, 27, 18, 50, tzinfo=timezone.utc),
        tle=TLEOrbitDefinition(VANGUARD_LINE1, VANGUARD_LINE2, "Vanguard"),
    )
    assert Project.from_dict(Project(orbit=definition).to_dict()).orbit == definition
    legacy = Project().to_dict()
    assert "orbit" not in legacy
    assert Project.from_dict(legacy).orbit is None


@pytest.mark.parametrize(
    "elements",
    [
        dict(semi_major_axis_m=WGS84_A),
        dict(eccentricity=-0.1),
        dict(eccentricity=1),
        dict(semi_major_axis_m=7e6, eccentricity=0.2),
        dict(inclination_deg=181),
        dict(mean_anomaly_deg=np.nan),
    ],
)
def test_invalid_keplerian_definitions(elements):
    with pytest.raises(ValueError):
        KeplerianOrbitDefinition(**elements)


@pytest.mark.parametrize("times", [[], [0, 0], [1, 0], [0, np.nan], [[0, 1]]])
def test_invalid_propagation_timebase(times):
    with pytest.raises(ValueError):
        KeplerianPropagator(KeplerianOrbitDefinition()).propagate(
            np.asarray(times), datetime(2026, 1, 1, tzinfo=timezone.utc)
        )


def test_orbit_definitions_require_matching_payload_and_utc():
    with pytest.raises(ValueError, match="TLE"):
        OrbitDefinition(OrbitType.TLE, datetime(2026, 1, 1, tzinfo=timezone.utc))
    with pytest.raises(ValueError, match="Keplerian"):
        OrbitDefinition(OrbitType.KEPLERIAN, datetime(2026, 1, 1, tzinfo=timezone.utc))
    with pytest.raises(ValueError, match="timezone-aware"):
        OrbitDefinition(
            OrbitType.KEPLERIAN, datetime(2026, 1, 1), keplerian=KeplerianOrbitDefinition()
        )


def test_orbit_state_arrays_are_immutable_snapshots():
    state = KeplerianPropagator(KeplerianOrbitDefinition()).propagate(
        np.array([0.0, 1.0]), datetime(2026, 1, 1, tzinfo=timezone.utc)
    )
    with pytest.raises(ValueError):
        state.r_teme_m[0, 0] = 0
    with pytest.raises(ValueError):
        state.r_teme_m.setflags(write=True)
