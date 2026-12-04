"""Piecewise exponential atmosphere for preliminary LEO analyses."""

import numpy as np
from numpy.typing import NDArray

from ..geometry.wgs84 import WGS84_OMEGA

_ALTITUDES_KM = np.array([0, 25, 50, 75, 100, 150, 200, 300, 400, 500, 700, 1000])
_DENSITIES = np.array(
    [
        1.225,
        4.008e-2,
        1.057e-3,
        3.206e-5,
        5.297e-7,
        2.070e-9,
        2.789e-10,
        2.418e-11,
        3.725e-12,
        6.967e-13,
        3.614e-14,
        3.019e-15,
    ]
)
_LOG_DENSITIES = np.log(_DENSITIES)


def rho_kg_m3(altitude_km: float, f107: float = 150.0) -> float:
    """Interpolate log density with a heuristic thermospheric F10.7 correction."""
    if not np.isfinite(altitude_km) or not np.isfinite(f107) or f107 <= 0.0:
        raise ValueError("Altitude must be finite and F10.7 must be finite and positive")
    log_density = np.interp(altitude_km, _ALTITUDES_KM, _LOG_DENSITIES)
    if altitude_km > _ALTITUDES_KM[-1]:
        slope = np.diff(_LOG_DENSITIES[-2:])[0] / np.diff(_ALTITUDES_KM[-2:])[0]
        log_density += slope * (altitude_km - _ALTITUDES_KM[-1])
    weight = np.clip((altitude_km - 100.0) / 200.0, 0.0, 1.0)
    return float(np.exp(log_density) * (f107 / 150.0) ** weight)


def relative_velocity_eci_m_s(
    r_eci_m: NDArray[np.float64], v_eci_m_s: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Return spacecraft velocity relative to a rigidly co-rotating atmosphere."""
    return v_eci_m_s - np.cross([0.0, 0.0, WGS84_OMEGA], r_eci_m)
