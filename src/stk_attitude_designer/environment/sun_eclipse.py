"""Low-precision solar ephemeris and finite-disc Earth occultation."""

from datetime import datetime

import numpy as np
from numpy.typing import NDArray

from ..geometry.wgs84 import WGS84_A, _unit, _vector
from ..orbit.time_utils import datetime_to_julian_split

AU_M = 149_597_870_700.0
SUN_RADIUS_M = 695_700_000.0


def sun_position_eci_m(epoch_utc: datetime) -> NDArray[np.float64]:
    """USNO approximate equatorial-of-date position, used here as TEME-like ECI."""
    jd, fraction = datetime_to_julian_split(epoch_utc)
    days = jd - 2451545.0 + fraction
    anomaly = np.deg2rad((357.529 + 0.98560028 * days) % 360.0)
    longitude = np.deg2rad(
        (280.459 + 0.98564736 * days) % 360.0
        + 1.915 * np.sin(anomaly)
        + 0.020 * np.sin(2.0 * anomaly)
    )
    obliquity = np.deg2rad(23.439 - 0.00000036 * days)
    distance = AU_M * (1.00014 - 0.01671 * np.cos(anomaly) - 0.00014 * np.cos(2 * anomaly))
    return distance * np.array(
        [
            np.cos(longitude),
            np.cos(obliquity) * np.sin(longitude),
            np.sin(obliquity) * np.sin(longitude),
        ]
    )


def shadow_fraction(r_eci_m: NDArray[np.float64], sun_eci_m: NDArray[np.float64]) -> float:
    """Return the visible fraction of the solar disc for a spherical Earth."""
    r_eci_m = _vector(r_eci_m, "Spacecraft position")
    solar_line = _vector(sun_eci_m, "Sun position") - r_eci_m
    radius = np.linalg.norm(r_eci_m)
    if radius <= WGS84_A:
        return 0.0
    earth = np.arcsin(WGS84_A / radius)
    solar = np.arcsin(SUN_RADIUS_M / np.linalg.norm(solar_line))
    separation = np.arctan2(np.linalg.norm(np.cross(r_eci_m, solar_line)), -r_eci_m @ solar_line)
    if separation >= earth + solar:
        return 1.0
    if separation <= abs(earth - solar):
        return float(1.0 - (min(earth, solar) / solar) ** 2)

    # Circle overlap in apparent angular coordinates (uniform solar disc).
    x = (separation**2 + solar**2 - earth**2) / (2 * separation)
    y = separation - x
    height = np.sqrt(max(0.0, solar**2 - x**2))
    overlap = (
        solar**2 * np.arccos(np.clip(x / solar, -1.0, 1.0))
        + earth**2 * np.arccos(np.clip(y / earth, -1.0, 1.0))
        - separation * height
    )
    return float(np.clip(1.0 - overlap / (np.pi * solar**2), 0.0, 1.0))


def beta_angle_deg(
    r_eci_m: NDArray[np.float64],
    v_eci_m_s: NDArray[np.float64],
    sun_dir_eci: NDArray[np.float64],
) -> float:
    """Signed angle from the orbital plane toward the Sun."""
    orbit_normal = _unit(np.cross(r_eci_m, v_eci_m_s), "Orbit normal")
    sun = _unit(sun_dir_eci, "Sun direction")
    return float(np.rad2deg(np.arcsin(np.clip(orbit_normal @ sun, -1.0, 1.0))))
