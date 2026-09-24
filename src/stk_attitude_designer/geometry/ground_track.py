"""Cartesian Earth-fixed footprint motion and local along/cross decomposition."""

from __future__ import annotations

from typing import Tuple

import numpy as np
from numpy.typing import NDArray

from .wgs84 import WGS84_A, WGS84_B


def _normalize_rows(vectors: NDArray[np.float64]) -> NDArray[np.float64]:
    scale = np.max(np.abs(vectors), axis=1)
    scaled = vectors / scale[:, None]
    return scaled / np.sqrt(np.sum(scaled * scaled, axis=1))[:, None]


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
    indices = np.flatnonzero(mask & np.all(np.isfinite(velocity), axis=1))
    if len(indices):
        normal_seed = centers[indices] / np.array([WGS84_A**2, WGS84_A**2, WGS84_B**2])
        normals = _normalize_rows(normal_seed)
        selected_velocity = velocity[indices]
        tangent_velocity = selected_velocity - (
            np.sum(selected_velocity * normals, axis=1)[:, None] * normals
        )
        velocity[indices] = tangent_velocity

        bases = []
        for column in (0, 1):
            axes = r_vvlh_to_ecef[indices, :, column]
            tangent = axes - np.sum(axes * normals, axis=1)[:, None] * normals
            norms = np.sqrt(np.sum(tangent * tangent, axis=1))
            normalized = np.full_like(tangent, np.nan)
            usable = norms > 1e-12
            normalized[usable] = tangent[usable] / norms[usable, None]
            bases.append(normalized)
        along[indices] = np.sum(tangent_velocity * bases[0], axis=1)
        cross[indices] = np.sum(tangent_velocity * bases[1], axis=1)
        speed[indices] = np.sqrt(np.sum(tangent_velocity * tangent_velocity, axis=1))
    return velocity, speed, along, cross
