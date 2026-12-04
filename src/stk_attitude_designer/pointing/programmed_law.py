"""Adapter from the existing attitude engine to the v4 pointing-law interface."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from ..domain.orbit import OrbitStateSeries
from ..domain.solution import AttitudeSolution
from ..geometry.sensor_footprint import body_to_vvlh_from_attitude_solution
from .base import PointingLaw


class ProgrammedAttitudeLaw(PointingLaw):
    def __init__(self, attitude: AttitudeSolution):
        self.attitude = attitude

    def evaluate(self, orbit: OrbitStateSeries) -> NDArray[np.float64]:
        return body_to_vvlh_from_attitude_solution(self.attitude, orbit)


def validate_programmed_matrices(
    matrices: NDArray[np.float64], orbit: OrbitStateSeries
) -> NDArray[np.float64]:
    value = np.asarray(matrices, dtype=float)
    if value.shape != (len(orbit.time_s), 3, 3) or not np.all(np.isfinite(value)):
        raise ValueError("Programmed Body-to-VVLH matrices must be finite N x 3 x 3")
    identity = value @ np.swapaxes(value, 1, 2)
    if not np.allclose(identity, np.eye(3), atol=1e-12, rtol=0) or not np.allclose(
        np.linalg.det(value), 1.0, atol=1e-12, rtol=0
    ):
        raise ValueError("Programmed attitudes must lie in SO(3)")
    return value
