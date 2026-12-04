"""Passive column-vector transforms: v_B = R_A_to_B @ v_A.

SGP4 returns TEME, NOT generic ECI or ECEF. Here Earth-fixed means nominal PEF
treated as ECEF: IAU-82 GMST, UT1 approximated by UTC, zero polar motion/LOD and
no small equinox terms. This is not an ITRF-grade conversion. Missing DUT1 of
0.9 s alone can shift equatorial longitude by about 420 m.

VVLH uses ECEF velocity: X along Earth-relative horizontal motion, Y to the
right, Z geocentric nadir (not ellipsoid-normal nadir). It is not inertial LVLH,
RTN or RIC. Nominal body X/Y/Z coincide with VVLH; sensor +Z is boresight under
identity mounting. Existing attitude machinery stores active body-to-reference
Hamilton scalar-last quaternions; invert at a passive reference-to-body boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import numpy as np
from numpy.typing import NDArray

from .wgs84 import WGS84_OMEGA, _immutable_vector, _unit, _vector


def compute_gmst_rad(jd: float, jd_fraction: float = 0.0) -> float:
    """IAU-82 GMST in [0, 2*pi), for UT1 Julian date (UTC approximation allowed).

    Optional split JD retains subsecond precision. Algebraically Vallado's
    gstime polynomial, reducing whole daily turns before angle conversion:
    https://github.com/CelesTrak/fundamentals-of-astrodynamics/blob/main/software/matlab/gstime.m
    See P1-01 in implementation_progress.md for the design erratum.
    """
    if not np.all(np.isfinite([jd, jd_fraction])):
        raise ValueError("Julian date must be finite")
    days = (jd - 2451545.0) + jd_fraction
    centuries = days / 36525.0
    seconds = (
        67310.54841
        + 86400.0 * (days % 1.0)
        + 8640184.812866 * centuries
        + 0.093104 * centuries**2
        - 6.2e-6 * centuries**3
    )
    return float((seconds % 86400.0) * (2.0 * np.pi / 86400.0))


def teme_to_ecef_matrix(jd: float, jd_fraction: float = 0.0) -> NDArray[np.float64]:
    """Passive TEME -> nominal Earth-fixed rotation; inverse is its transpose."""
    theta = compute_gmst_rad(jd, jd_fraction)
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])


def teme_to_ecef(
    r_teme: NDArray[np.float64],
    v_teme: NDArray[np.float64],
    jd: float,
    jd_fraction: float = 0.0,
) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Transform one TEME state (m, m/s) including rotating-frame transport.

    Matches Vallado teme2ecef with xp=yp=LOD=0 and eqeterms=0. SGP4 km and km/s
    must be converted by the caller. No inertial-to-Earth-fixed relabeling.
    """
    rotation = teme_to_ecef_matrix(jd, jd_fraction)
    position = rotation @ _vector(r_teme, "TEME position")
    velocity = rotation @ _vector(v_teme, "TEME velocity")
    velocity -= np.cross([0.0, 0.0, WGS84_OMEGA], position)
    return position, velocity


@dataclass(frozen=True)
class VVLHFrame:
    """Right-handed local frame with immutable unit axes expressed in ECEF."""

    x_axis: NDArray[np.float64]
    y_axis: NDArray[np.float64]
    z_axis: NDArray[np.float64]

    def __post_init__(self) -> None:
        for name in ("x_axis", "y_axis", "z_axis"):
            object.__setattr__(self, name, _immutable_vector(getattr(self, name), name))
        matrix = self.r_ecef_to_vvlh
        if (
            not np.allclose(matrix @ matrix.T, np.eye(3), atol=1e-14, rtol=0)
            or abs(np.linalg.det(matrix) - 1.0) > 1e-14
        ):
            raise ValueError("VVLH axes must be a right-handed orthonormal basis")

    @property
    def r_ecef_to_vvlh(self) -> NDArray[np.float64]:
        return np.vstack([self.x_axis, self.y_axis, self.z_axis])

    @property
    def r_vvlh_to_ecef(self) -> NDArray[np.float64]:
        return self.r_ecef_to_vvlh.T


def construct_vvlh_frame(
    r_ecef: NDArray[np.float64],
    v_ecef: NDArray[np.float64],
) -> VVLHFrame:
    """Build Earth-relative VVLH; reject stationary or near-radial states.

    The singularity tolerance is dimensionless: sine of angle between r and v
    must exceed 1e-12. No arbitrary velocity/nadir substitute is introduced.
    """
    radial = _unit(r_ecef, "ECEF position")
    velocity = _unit(v_ecef, "ECEF velocity")
    z_axis = -radial
    cross = np.cross(velocity, radial)
    norm = np.linalg.norm(cross)
    if norm <= 1e-12:
        raise ValueError("ECEF velocity is radial or nearly radial; VVLH is undefined")
    y_axis = cross / norm
    x_axis = _unit(np.cross(y_axis, z_axis), "Along-track")
    # Re-orthogonalize to suppress cancellation near the singularity threshold.
    y_axis = _unit(np.cross(z_axis, x_axis), "Cross-track")
    return VVLHFrame(x_axis, y_axis, z_axis)
