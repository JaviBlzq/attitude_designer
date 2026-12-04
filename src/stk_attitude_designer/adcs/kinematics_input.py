"""SI body kinematics adapter into the existing ADCS and payload engine."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ..domain.mission_solution import immutable_float_array
from ..domain.solution import EngineeringEvent


@dataclass(frozen=True)
class AdcsKinematics:
    """Physical body rates include orbital transport; no Euler derivatives exist."""

    time_s: NDArray[np.float64]
    body_rate_rad_s: NDArray[np.float64]
    body_accel_rad_s2: NDArray[np.float64]
    off_nadir_deg: NDArray[np.float64]
    events: tuple[EngineeringEvent, ...] = ()

    def __post_init__(self):
        n = len(self.time_s)
        for name, shape in (
            ("time_s", (n,)),
            ("body_rate_rad_s", (n, 3)),
            ("body_accel_rad_s2", (n, 3)),
            ("off_nadir_deg", (n,)),
        ):
            object.__setattr__(self, name, immutable_float_array(getattr(self, name), shape, name))
        if n < 2 or np.any(np.diff(self.time_s) <= 0):
            raise ValueError("ADCS kinematics require a strictly increasing timebase")

    @property
    def body_rate_deg_s(self):
        return np.rad2deg(self.body_rate_rad_s)

    @property
    def body_accel_deg_s2(self):
        return np.rad2deg(self.body_accel_rad_s2)
