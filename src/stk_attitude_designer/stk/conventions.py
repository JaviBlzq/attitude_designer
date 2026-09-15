"""The single boundary for SciPy/STK rotation representation differences."""

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation

from ..engine.rotations import unwrap_quaternion_signs, ypr321_to_body_to_reference


class StkConventions:
    """STK 13 YPR/quaternion convention conversion.

    Public angles are roll, pitch, yaw. STK YPR 321 applies yaw about reference Z,
    pitch about reference Y, then roll about reference X. Internally a SciPy
    ``Rotation`` maps body vectors into the reference frame. STK files require the
    inverse transform, reference-to-body, in q1 q2 q3 q4 (scalar last) order.
    """

    sequence = "321"
    scipy_extrinsic_sequence = "zyx"

    @staticmethod
    def from_ypr(roll_deg, pitch_deg, yaw_deg) -> Rotation:
        if np.ndim(roll_deg) == np.ndim(pitch_deg) == np.ndim(yaw_deg) == 0:
            return Rotation.from_euler("zyx", [yaw_deg, pitch_deg, roll_deg], degrees=True)
        return ypr321_to_body_to_reference(
            np.atleast_1d(roll_deg), np.atleast_1d(pitch_deg), np.atleast_1d(yaw_deg)
        )

    @staticmethod
    def to_stk_quaternions(body_to_reference: Rotation) -> NDArray[np.float64]:
        return unwrap_quaternion_signs(np.atleast_2d(body_to_reference.inv().as_quat()))

    @staticmethod
    def from_stk_quaternions(quaternions: NDArray[np.float64]) -> Rotation:
        raw = np.asarray(quaternions)
        scalar = raw.ndim == 1 or raw.shape == (1, 4)
        q = unwrap_quaternion_signs(np.atleast_2d(quaternions))
        return Rotation.from_quat(q[0] if scalar else q).inv()
