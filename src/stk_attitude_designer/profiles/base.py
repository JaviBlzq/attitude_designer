"""One-axis analytical profile interfaces."""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class MotionSample:
    angle_deg: NDArray[np.float64]
    rate_deg_s: NDArray[np.float64]
    accel_deg_s2: NDArray[np.float64]
    jerk_deg_s3: NDArray[np.float64]
    discontinuities_s: tuple[float, ...] = ()


class MotionProfile(Protocol):
    duration_s: float

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample: ...


def checked_times(time_s: NDArray[np.float64], duration_s: float) -> NDArray[np.float64]:
    if duration_s <= 0:
        raise ValueError("Profile duration must be positive")
    return np.clip(np.asarray(time_s, dtype=float), 0.0, duration_s)
