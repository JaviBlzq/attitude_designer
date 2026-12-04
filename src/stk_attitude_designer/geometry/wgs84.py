"""WGS84 ellipsoid geometry, in metres/radians unless explicitly named otherwise.

No terrain, geoid or spherical approximation is used. Constants follow NGA WGS84:
https://earth-info.nga.mil/index.php?dir=wgs84&action=wgs84
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
from numpy.typing import NDArray

WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_B = WGS84_A * (1.0 - WGS84_F)
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)
WGS84_E_PRIME2 = WGS84_E2 / (1.0 - WGS84_E2)
WGS84_MU = 3.986004418e14  # m^3 / s^2 (not SGP4's WGS72 gravity constant)
WGS84_OMEGA = 7.2921150e-5  # rad / s


def _vector(value: NDArray[np.float64], name: str) -> NDArray[np.float64]:
    result = np.asarray(value, dtype=np.float64)
    if result.shape != (3,) or not np.all(np.isfinite(result)):
        raise ValueError(f"{name} must be a finite vector of shape (3,)")
    return result


def _unit(value: NDArray[np.float64], name: str) -> NDArray[np.float64]:
    result = _vector(value, name)
    scale = float(np.max(np.abs(result)))
    if scale == 0.0:
        raise ValueError(f"{name} must be nonzero")
    scaled = result / scale
    return scaled / np.linalg.norm(scaled)


def _immutable_vector(value: NDArray[np.float64], name: str) -> NDArray[np.float64]:
    # Bytes backing prevents re-enabling writes as well as caller alias mutation.
    return np.frombuffer(_vector(value, name).tobytes(), dtype=np.float64)


def geodetic_to_ecef(lat_rad: float, lon_rad: float, alt_m: float) -> NDArray[np.float64]:
    """Convert geodetic latitude/longitude (radians), ellipsoid height (m) to ECEF."""
    if not np.all(np.isfinite([lat_rad, lon_rad, alt_m])):
        raise ValueError("Geodetic coordinates must be finite")
    if not -np.pi / 2 <= lat_rad <= np.pi / 2:
        raise ValueError("Geodetic latitude must lie in [-pi/2, pi/2]")
    sin_lat, cos_lat = np.sin(lat_rad), np.cos(lat_rad)
    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * sin_lat**2)
    return np.array(
        [
            (n + alt_m) * cos_lat * np.cos(lon_rad),
            (n + alt_m) * cos_lat * np.sin(lon_rad),
            (n * (1.0 - WGS84_E2) + alt_m) * sin_lat,
        ]
    )


def ecef_to_geodetic(ecef: NDArray[np.float64]) -> Tuple[float, float, float]:
    """Return geodetic (latitude rad, longitude rad, ellipsoid height m).

    Bowring initialization followed by bounded refinement meets the micrometre
    roundtrip gate at LEO heights. Deep interior (radius < b/2), including the
    undefined origin, is outside this mission-geometry API's domain.
    Longitude at the exact pole is conventionally zero.
    """
    x, y, z = _vector(ecef, "ECEF position")
    p = np.hypot(x, y)
    radius = np.hypot(p, z)
    if not np.isfinite(radius) or radius < WGS84_B / 2:
        raise ValueError("ECEF position is outside the supported near-Earth/exterior domain")
    if p == 0.0:
        return float(np.copysign(np.pi / 2, z)), 0.0, float(abs(z) - WGS84_B)
    lon = np.arctan2(y, x)
    theta = np.arctan2(z, p * (1.0 - WGS84_F))
    lat = np.arctan2(
        z + WGS84_E_PRIME2 * WGS84_B * np.sin(theta) ** 3,
        p - WGS84_E2 * WGS84_A * np.cos(theta) ** 3,
    )
    for _ in range(12):
        n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * np.sin(lat) ** 2)
        refined = np.arctan2(z + WGS84_E2 * n * np.sin(lat), p)
        delta = abs(refined - lat)
        lat = refined
        if delta <= 2.0 * np.finfo(float).eps:
            break
    else:
        raise ValueError("Geodetic latitude refinement did not converge")
    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * np.sin(lat) ** 2)
    if abs(lat) < np.pi / 4:
        height = p / np.cos(lat) - n
    else:
        height = z / np.sin(lat) - n * (1.0 - WGS84_E2)
    return float(lat), float(lon), float(height)


def ecef_to_geodetic_batch(
    ecef: NDArray[np.float64],
) -> Tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Vectorized Bowring conversion for an array with final dimension three.

    The equations, per-point convergence threshold, pole convention, and
    supported-domain checks match :func:`ecef_to_geodetic`.
    """
    points = np.asarray(ecef, dtype=np.float64)
    if points.ndim < 2 or points.shape[-1] != 3 or not np.all(np.isfinite(points)):
        raise ValueError("ECEF positions must be a finite array with final dimension 3")
    x, y, z = np.moveaxis(points, -1, 0)
    p = np.hypot(x, y)
    radius = np.hypot(p, z)
    if np.any(radius < WGS84_B / 2):
        raise ValueError("ECEF position is outside the supported near-Earth/exterior domain")

    poles = p == 0.0
    lon = np.where(poles, 0.0, np.arctan2(y, x))
    theta = np.arctan2(z, p * (1.0 - WGS84_F))
    lat = np.arctan2(
        z + WGS84_E_PRIME2 * WGS84_B * np.sin(theta) ** 3,
        p - WGS84_E2 * WGS84_A * np.cos(theta) ** 3,
    )
    lat = np.where(poles, np.copysign(np.pi / 2, z), lat)
    active = ~poles
    threshold = 2.0 * np.finfo(float).eps
    for _ in range(12):
        if not np.any(active):
            break
        n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * np.sin(lat) ** 2)
        refined = np.arctan2(z + WGS84_E2 * n * np.sin(lat), p)
        delta = np.abs(refined - lat)
        lat = np.where(active, refined, lat)
        active &= delta > threshold
    if np.any(active):
        raise ValueError("Geodetic latitude refinement did not converge")

    n = WGS84_A / np.sqrt(1.0 - WGS84_E2 * np.sin(lat) ** 2)
    with np.errstate(divide="ignore", invalid="ignore"):
        equatorial_height = p / np.cos(lat) - n
        polar_height = z / np.sin(lat) - n * (1.0 - WGS84_E2)
    height = np.where(np.abs(lat) < np.pi / 4, equatorial_height, polar_height)
    height = np.where(poles, np.abs(z) - WGS84_B, height)
    return lat, lon, height


def surface_normal_ecef(point_ecef: NDArray[np.float64]) -> NDArray[np.float64]:
    """Outward ellipsoid-gradient normal; generally not the geocentric radial."""
    point = _vector(point_ecef, "Surface point")
    return _unit(point / np.array([WGS84_A**2, WGS84_A**2, WGS84_B**2]), "Normal")


@dataclass(frozen=True)
class GroundIntersection:
    """Forward surface hit; intercept array is an immutable owned snapshot."""

    intercept_ecef: NDArray[np.float64]
    lat_deg: float
    lon_deg: float
    slant_range_km: float
    off_nadir_deg: float
    incidence_deg: float
    elevation_deg: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "intercept_ecef", _immutable_vector(self.intercept_ecef, "Hit"))


@dataclass(frozen=True)
class GroundIntersectionBatch:
    """Dense batch of WGS84 ray results; invalid entries contain NaN values."""

    intercept_ecef: NDArray[np.float64]
    lat_deg: NDArray[np.float64]
    lon_deg: NDArray[np.float64]
    slant_range_km: NDArray[np.float64]
    off_nadir_deg: NDArray[np.float64]
    incidence_deg: NDArray[np.float64]
    elevation_deg: NDArray[np.float64]
    valid: NDArray[np.bool_]


def _angle_deg(a: NDArray[np.float64], b: NDArray[np.float64]) -> float:
    return float(np.rad2deg(np.arctan2(np.linalg.norm(np.cross(a, b)), np.dot(a, b))))


def intersect_ray_wgs84(
    sat_ecef: NDArray[np.float64],
    ray_ecef: NDArray[np.float64],
    vvlh_nadir: Optional[NDArray[np.float64]] = None,
) -> Optional[GroundIntersection]:
    """First forward WGS84 hit from an exterior origin, or None for a space miss.

    Nonzero directions are normalized, so slant range is always physical metres
    converted to km. Malformed vectors, zero directions and origins on/inside
    Earth raise ValueError, distinct from a valid ray missing Earth. Tangency is
    accepted only within a scale-relative floating-point discriminant tolerance.
    No footprint or fallback ground point is fabricated.
    """
    sat = _vector(sat_ecef, "Ray origin")
    ray = _unit(ray_ecef, "Ray direction")
    nadir = _unit(-sat if vvlh_nadir is None else vvlh_nadir, "Nadir")
    axes = np.array([WGS84_A, WGS84_A, WGS84_B])
    scaled_sat, scaled_ray = sat / axes, ray / axes
    c = float(np.dot(scaled_sat, scaled_sat) - 1.0)
    if not np.isfinite(c) or c <= 0:
        raise ValueError("Ray origin must lie strictly outside the WGS84 ellipsoid")
    a = float(np.dot(scaled_ray, scaled_ray))
    b = float(2.0 * np.dot(scaled_sat, scaled_ray))
    if b >= 0:
        return None
    discriminant = b * b - 4.0 * a * c
    tolerance = 8.0 * np.finfo(float).eps * (b * b + 4.0 * a * c)
    if discriminant < -tolerance:
        return None
    # Stable smaller root: avoids subtracting nearly equal values near surface.
    distance = 2.0 * c / (-b + np.sqrt(max(0.0, discriminant)))
    point = sat + distance * ray
    lat, lon, _ = ecef_to_geodetic(point)
    incidence = _angle_deg(-ray, surface_normal_ecef(point))
    return GroundIntersection(
        intercept_ecef=point,
        lat_deg=float(np.rad2deg(lat)),
        lon_deg=float(np.rad2deg(lon)),
        slant_range_km=float(distance / 1000.0),
        off_nadir_deg=_angle_deg(ray, nadir),
        incidence_deg=incidence,
        elevation_deg=90.0 - incidence,
    )


def _unit_last_axis(value: NDArray[np.float64], name: str) -> NDArray[np.float64]:
    result = np.asarray(value, dtype=np.float64)
    if result.shape[-1:] != (3,) or not np.all(np.isfinite(result)):
        raise ValueError(f"{name} must be a finite array with final dimension 3")
    scale = np.max(np.abs(result), axis=-1)
    if np.any(scale == 0.0):
        raise ValueError(f"{name} must be nonzero")
    scaled = result / scale[..., None]
    return scaled / np.sqrt(np.sum(scaled * scaled, axis=-1))[..., None]


def _angle_deg_batch(
    first: NDArray[np.float64], second: NDArray[np.float64]
) -> NDArray[np.float64]:
    cross_norm = np.sqrt(np.sum(np.cross(first, second) ** 2, axis=-1))
    dot = np.sum(first * second, axis=-1)
    return np.rad2deg(np.arctan2(cross_norm, dot))


def intersect_rays_wgs84(
    sat_ecef: NDArray[np.float64],
    ray_ecef: NDArray[np.float64],
    vvlh_nadir: Optional[NDArray[np.float64]] = None,
) -> GroundIntersectionBatch:
    """Batch equivalent of :func:`intersect_ray_wgs84` using broadcasting.

    Origins, directions, and optional nadirs may contain broadcastable leading
    dimensions; each final dimension must contain one three-vector.
    """
    origins = np.asarray(sat_ecef, dtype=np.float64)
    directions = np.asarray(ray_ecef, dtype=np.float64)
    if origins.shape[-1:] != (3,) or directions.shape[-1:] != (3,):
        raise ValueError("Ray arrays must have final dimension 3")
    try:
        origins, directions = np.broadcast_arrays(origins, directions)
    except ValueError as exc:
        raise ValueError("Ray origins and directions must be broadcastable") from exc
    if not np.all(np.isfinite(origins)):
        raise ValueError("Ray origin must be finite")
    rays = _unit_last_axis(directions, "Ray direction")
    if vvlh_nadir is None:
        nadir_values = -origins
    else:
        try:
            nadir_values = np.broadcast_to(np.asarray(vvlh_nadir, dtype=np.float64), origins.shape)
        except ValueError as exc:
            raise ValueError("Nadir must be broadcastable to the ray batch") from exc
    nadirs = _unit_last_axis(nadir_values, "Nadir")

    axes = np.array([WGS84_A, WGS84_A, WGS84_B])
    scaled_origins = origins / axes
    scaled_rays = rays / axes
    c = np.sum(scaled_origins * scaled_origins, axis=-1) - 1.0
    if np.any(~np.isfinite(c)) or np.any(c <= 0):
        raise ValueError("Ray origin must lie strictly outside the WGS84 ellipsoid")
    a = np.sum(scaled_rays * scaled_rays, axis=-1)
    b = 2.0 * np.sum(scaled_origins * scaled_rays, axis=-1)
    discriminant = b * b - 4.0 * a * c
    tolerance = 8.0 * np.finfo(float).eps * (b * b + 4.0 * a * c)
    valid = (b < 0.0) & (discriminant >= -tolerance)
    denominator = -b + np.sqrt(np.maximum(0.0, discriminant))
    distance = np.full(c.shape, np.nan)
    distance[valid] = 2.0 * c[valid] / denominator[valid]
    points = origins + distance[..., None] * rays

    lat = np.full(c.shape, np.nan)
    lon = np.full(c.shape, np.nan)
    incidence = np.full(c.shape, np.nan)
    if np.any(valid):
        lat[valid], lon[valid], _ = ecef_to_geodetic_batch(points[valid])
        normals = _unit_last_axis(points[valid] / axes**2, "Normal")
        incidence[valid] = _angle_deg_batch(-rays[valid], normals)
    off_nadir = _angle_deg_batch(rays, nadirs)
    off_nadir[~valid] = np.nan
    return GroundIntersectionBatch(
        points,
        np.rad2deg(lat),
        np.rad2deg(lon),
        distance / 1000.0,
        off_nadir,
        incidence,
        90.0 - incidence,
        valid,
    )
