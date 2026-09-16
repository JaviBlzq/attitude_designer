"""Cartesian Earth-fixed footprint motion and local along/cross decomposition."""

from __future__ import annotations

from typing import Tuple

import numpy as np
from numpy.typing import NDArray

from .wgs84 import surface_normal_ecef


def _differentiate_valid_runs(
    time_s: NDArray[np.float64], points_ecef: NDArray[np.float64], valid: NDArray[np.bool_]
) -> NDArray[np.float64]:
    velocity = np.full_like(points_ecef, np.nan, dtype=float)
    starts = np.flatnonzero(valid & np.r_[True, ~valid[:-1]])
    ends = np.flatnonzero(valid & np.r_[~valid[1:], True]) + 1
    for start, end in zip(starts, ends):
        count = end - start
        if count < 2:
            continue
        edge_order = 2 if count >= 3 else 1
        velocity[start:end] = np.gradient(
            points_ecef[start:end], time_s[start:end], axis=0, edge_order=edge_order
        )
    return velocity


def ground_motion_from_centers(
    time_s: NDArray[np.float64],
    centers_ecef_m: NDArray[np.float64],
    valid: NDArray[np.bool_],
    r_vvlh_to_ecef: NDArray[np.float64],
) -> Tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Differentiate ECEF surface points, never latitude/longitude or satellite speed.

    The derivative is projected into the WGS84 tangent plane. Along/cross bases
    are the satellite VVLH X/Y axes projected into that same local tangent plane.
    """
    time = np.asarray(time_s, dtype=float)
    centers = np.asarray(centers_ecef_m, dtype=float)
    mask = np.asarray(valid, dtype=bool)
    if time.ndim != 1 or centers.shape != (len(time), 3) or mask.shape != (len(time),):
        raise ValueError("Ground-motion arrays must share one N-sample timebase")
    velocity = _differentiate_valid_runs(time, centers, mask)
    along = np.full(len(time), np.nan)
    cross = np.full(len(time), np.nan)
    speed = np.full(len(time), np.nan)
    for index in np.flatnonzero(mask & np.all(np.isfinite(velocity), axis=1)):
        normal = surface_normal_ecef(centers[index])
        tangent_velocity = velocity[index] - np.dot(velocity[index], normal) * normal
        velocity[index] = tangent_velocity
        bases = []
        for axis in (r_vvlh_to_ecef[index, :, 0], r_vvlh_to_ecef[index, :, 1]):
            tangent = axis - np.dot(axis, normal) * normal
            norm = np.linalg.norm(tangent)
            bases.append(tangent / norm if norm > 1e-12 else np.full(3, np.nan))
        along[index] = np.dot(tangent_velocity, bases[0])
        cross[index] = np.dot(tangent_velocity, bases[1])
        speed[index] = np.linalg.norm(tangent_velocity)
    return velocity, speed, along, cross
