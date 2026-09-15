"""STK YPR 321 attitude composition and quaternion continuity helpers."""

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation


def ypr321_to_body_to_reference_quaternions(
    roll_deg: NDArray[np.float64],
    pitch_deg: NDArray[np.float64],
    yaw_deg: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Return vectorized scalar-last quaternions for STK extrinsic YPR 321.

    The active body-to-reference rotation is ``Rx(roll) Ry(pitch) Rz(yaw)``.
    This is SciPy's lower-case extrinsic ``zyx`` sequence with inputs ordered as
    yaw, pitch, roll.  Expanding that exact Hamilton product avoids the general
    Euler parser and intermediate matrices in the timeline hot path.
    """
    roll, pitch, yaw = np.broadcast_arrays(
        np.asarray(roll_deg, dtype=float),
        np.asarray(pitch_deg, dtype=float),
        np.asarray(yaw_deg, dtype=float),
    )
    if roll.ndim != 1 or not np.all(np.isfinite(np.stack((roll, pitch, yaw)))):
        raise ValueError("Roll, pitch, and yaw must be finite one-dimensional arrays")
    half_scale = np.pi / 360.0
    sr, cr = np.sin(roll * half_scale), np.cos(roll * half_scale)
    sp, cp = np.sin(pitch * half_scale), np.cos(pitch * half_scale)
    sy, cy = np.sin(yaw * half_scale), np.cos(yaw * half_scale)
    return np.column_stack(
        (
            cr * sp * sy + sr * cp * cy,
            cr * sp * cy - sr * cp * sy,
            cr * cp * sy + sr * sp * cy,
            cr * cp * cy - sr * sp * sy,
        )
    )


def ypr321_to_body_to_reference(
    roll_deg: NDArray[np.float64], pitch_deg: NDArray[np.float64], yaw_deg: NDArray[np.float64]
) -> Rotation:
    """Build body-to-reference orientations from fixed-reference-axis STK YPR 321.

    STK YPR rotations are about the original reference Z, Y and X axes, not the
    moving axes used by aviation Euler angles.  SciPy's lower-case ``zyx`` is the
    matching extrinsic sequence.  This active body-to-reference representation is
    inverted only at the STK adapter boundary.
    """
    return Rotation.from_quat(
        ypr321_to_body_to_reference_quaternions(roll_deg, pitch_deg, yaw_deg)
    )


def unwrap_quaternion_signs(quaternions: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return normalized scalar-last quaternions without double-cover sign jumps."""
    q = np.asarray(quaternions, dtype=float).copy()
    if q.ndim != 2 or q.shape[1] != 4 or not np.all(np.isfinite(q)):
        raise ValueError("Quaternions must be a finite N x 4 array")
    norms = np.linalg.norm(q, axis=1)
    if np.any(norms < 1e-15):
        raise ValueError("Zero-norm quaternion")
    q /= norms[:, None]
    if len(q) > 1:
        # If d_i is the sign of raw(q_i dot q_{i-1}), the correction at i is
        # s_i=s_{i-1}*d_i.  The cumulative product is therefore exactly the
        # sequential algorithm, including multiple/alternating input flips.
        adjacent_dots = np.sum(q[1:] * q[:-1], axis=1)
        transitions = np.where(adjacent_dots < 0.0, -1.0, 1.0)
        q[1:] *= np.cumprod(transitions)[:, None]
    return q
