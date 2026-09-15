"""Rotation-based physical body kinematics."""

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation


def derivative(values: NDArray[np.float64], time_s: NDArray[np.float64]) -> NDArray[np.float64]:
    """Differentiate a sampled scalar/vector signal with second-order boundaries."""
    if len(time_s) < 2:
        return np.zeros_like(values)
    edge_order = 2 if len(time_s) >= 3 else 1
    return np.gradient(values, time_s, axis=0, edge_order=edge_order)


def body_rates_from_rotations(
    rotations_body_to_reference: Rotation, time_s: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Compute body-frame angular rate using SO(3) logarithms.

    Interval increments ``R[i]^-1 R[i+1]`` are expressed in the local/body frame.
    Adjacent interval rates are duration-weighted onto samples; this avoids Euler
    rate assumptions and remains well behaved near Euler singularities.
    """
    n = len(time_s)
    if n < 2:
        return np.zeros((n, 3))
    dt = np.diff(time_s)
    if np.any(dt <= 0):
        raise ValueError("Times must be strictly increasing")
    relative = rotations_body_to_reference[:-1].inv() * rotations_body_to_reference[1:]
    interval = relative.as_rotvec() / dt[:, None]
    sample = np.empty((n, 3), dtype=float)
    sample[0] = interval[0]
    sample[-1] = interval[-1]
    if n > 2:
        w1 = dt[1:, None]
        w2 = dt[:-1, None]
        sample[1:-1] = (interval[:-1] * w1 + interval[1:] * w2) / (w1 + w2)
    return np.rad2deg(sample)


def body_kinematics(
    rotations: Rotation, time_s: NDArray[np.float64]
) -> tuple[NDArray, NDArray, NDArray]:
    rate = body_rates_from_rotations(rotations, time_s)
    accel = derivative(rate, time_s)
    jerk = derivative(accel, time_s)
    return rate, accel, jerk
