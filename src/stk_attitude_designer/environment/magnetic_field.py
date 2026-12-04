"""WMM2025 internal field truncated to degree two, in SI units."""

from datetime import datetime

import numpy as np
from numpy.typing import NDArray

from ..domain.orbit import require_utc
from ..geometry.frames import teme_to_ecef_matrix
from ..geometry.wgs84 import _vector
from ..orbit.time_utils import datetime_to_julian_split

_REFERENCE_RADIUS_M = 6_371_200.0
# NOAA WMM2025 Table 2, ordered g10, g11, h11, g20, g21, h21, g22, h22.
_COEFFICIENTS_NT = np.array([-29351.8, -1410.8, 4545.4, -2556.6, 2951.1, -3133.6, 1649.3, -815.1])
_DRIFT_NT_PER_YEAR = np.array([12.0, 9.7, -21.5, -11.6, -5.2, -27.7, -8.0, -12.1])


def B_ecef_T(r_ecef_m: NDArray[np.float64], epoch_utc: datetime) -> NDArray[np.float64]:
    """Evaluate the tilted dipole and Schmidt-normalized quadrupole in ECEF."""
    epoch = require_utc(epoch_utc, "magnetic field epoch")
    start = datetime(epoch.year, 1, 1, tzinfo=epoch.tzinfo)
    end = datetime(epoch.year + 1, 1, 1, tzinfo=epoch.tzinfo) if epoch.year < 9999 else None
    year_length = (end - start).days if end else 365
    year = epoch.year + (epoch - start).total_seconds() / (year_length * 86400)
    years = np.clip(year - 2025.0, 0.0, 5.0)
    g10, g11, h11, g20, g21, h21, g22, h22 = _COEFFICIENTS_NT + years * _DRIFT_NT_PER_YEAR

    position = _vector(r_ecef_m, "ECEF position")
    radius = np.linalg.norm(position)
    if radius == 0.0:
        raise ValueError("Magnetic field requires a nonzero geocentric radius")
    n = position / radius
    scale = _REFERENCE_RADIUS_M / radius
    dipole = np.array([g11, h11, g10])
    root3 = np.sqrt(3.0)
    quadrupole = 0.5 * np.array(
        [
            [-g20 + root3 * g22, root3 * h22, root3 * g21],
            [root3 * h22, -g20 - root3 * g22, root3 * h21],
            [root3 * g21, root3 * h21, 2 * g20],
        ]
    )
    # Negative gradient of the degree-one and degree-two scalar potentials.
    qn = quadrupole @ n
    return 1e-9 * (
        scale**3 * (3 * (dipole @ n) * n - dipole) + scale**4 * (5 * (n @ qn) * n - 2 * qn)
    )


def B_eci_T(r_eci_m: NDArray[np.float64], epoch_utc: datetime) -> NDArray[np.float64]:
    """Evaluate the field at a TEME-like inertial position and return TEME axes."""
    rotation = teme_to_ecef_matrix(*datetime_to_julian_split(epoch_utc))
    return rotation.T @ B_ecef_T(rotation @ r_eci_m, epoch_utc)
