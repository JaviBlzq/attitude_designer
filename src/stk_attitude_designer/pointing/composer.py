"""SO(3) composition and physical body kinematics for v4 pointing laws."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation

from ..domain.orbit import OrbitStateSeries
from ..engine.kinematics import body_kinematics
from ..geometry.frames import teme_to_ecef_matrix
from ..orbit.time_utils import datetime_to_julian_split


def minimal_active_rotation(
    source: NDArray[np.float64], target: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Return the shortest active rotation mapping one unit direction to another."""
    first = np.asarray(source, dtype=float).copy()
    second = np.asarray(target, dtype=float).copy()
    first /= np.linalg.norm(first)
    second /= np.linalg.norm(second)
    dot = float(np.clip(np.dot(first, second), -1.0, 1.0))
    if dot > 1.0 - 1e-14:
        return np.eye(3)
    if dot < -1.0 + 1e-14:
        basis = np.eye(3)[int(np.argmin(np.abs(first)))]
        axis = np.cross(first, basis)
        axis /= np.linalg.norm(axis)
        return Rotation.from_rotvec(np.pi * axis).as_matrix()
    cross = np.cross(first, second)
    quaternion = np.r_[cross, 1.0 + dot]
    quaternion /= np.linalg.norm(quaternion)
    return Rotation.from_quat(quaternion).as_matrix()


def compose_programmed_correction(
    programmed_body_to_vvlh: NDArray[np.float64], correction_body: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Compose active local correction on the right; never add Euler angles."""
    return np.asarray(programmed_body_to_vvlh) @ np.asarray(correction_body)


def body_to_teme_matrices(
    orbit: OrbitStateSeries, body_to_vvlh: NDArray[np.float64]
) -> NDArray[np.float64]:
    result = np.empty_like(body_to_vvlh)
    for index, timestamp in enumerate(orbit.datetime_utc):
        jd, fraction = datetime_to_julian_split(timestamp)
        ecef_to_teme = teme_to_ecef_matrix(jd, fraction).T
        result[index] = ecef_to_teme @ orbit.r_ecef_to_vvlh[index].T @ body_to_vvlh[index]
    return result


def inertial_body_kinematics(
    orbit: OrbitStateSeries, body_to_vvlh: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Return approximate TEME-inertial body rate/acceleration in rad/s and rad/s²."""
    body_to_teme = body_to_teme_matrices(orbit, body_to_vvlh)
    rate_deg, accel_deg, _ = body_kinematics(Rotation.from_matrix(body_to_teme), orbit.time_s)
    return np.deg2rad(rate_deg), np.deg2rad(accel_deg)
