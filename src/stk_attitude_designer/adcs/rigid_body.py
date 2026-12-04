"""Rigid-body torque calculation using Euler's rotational equation."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


def required_body_torque(
    inertia_kgm2: NDArray[np.float64],
    body_rate_deg_s: NDArray[np.float64],
    body_accel_deg_s2: NDArray[np.float64],
    wheel_momentum_body_Nms: np.ndarray | None = None,
) -> NDArray[np.float64]:
    """Return ``I*omega_dot + omega x (I*omega)`` in N*m.

    The attitude engine exposes degrees for presentation; conversion to SI occurs
    exactly once at this dynamics boundary.
    """
    inertia = np.asarray(inertia_kgm2, dtype=float)
    rate = np.deg2rad(np.asarray(body_rate_deg_s, dtype=float))
    accel = np.deg2rad(np.asarray(body_accel_deg_s2, dtype=float))
    if inertia.shape != (3, 3) or rate.ndim != 2 or rate.shape[1] != 3:
        raise ValueError("Inertia must be 3x3 and body rates must be N x 3")
    if accel.shape != rate.shape:
        raise ValueError("Body acceleration shape must match body rate")
    angular_momentum = rate @ inertia.T
    if wheel_momentum_body_Nms is not None:
        h = np.asarray(wheel_momentum_body_Nms, dtype=float)
        if h.shape not in ((3,), rate.shape):
            raise ValueError("Wheel momentum must be a body vector or N x 3")
        angular_momentum += h
    return accel @ inertia.T + np.cross(rate, angular_momentum)
