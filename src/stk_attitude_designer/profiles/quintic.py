from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .base import MotionSample, checked_times


@dataclass(frozen=True)
class QuinticProfile:
    start_deg: float
    end_deg: float
    duration_s: float

    @classmethod
    def constraints_driven(
        cls, cls_start: float, cls_end: float, max_rate_deg_s: float, max_accel_deg_s2: float
    ) -> "QuinticProfile":
        d = abs(cls_end - cls_start)
        if d == 0:
            return cls(cls_start, cls_end, 1e-6)
        if max_rate_deg_s <= 0 or max_accel_deg_s2 <= 0:
            raise ValueError("Quintic limits must be positive")
        # maxima of 30u²(1-u)² and 60u(1-u)(1-2u)
        duration = max(
            1.875 * d / max_rate_deg_s, np.sqrt(5.773502691896258 * d / max_accel_deg_s2)
        )
        return cls(cls_start, cls_end, float(duration))

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        t = checked_times(time_s, self.duration_s)
        u = t / self.duration_s
        d = self.end_deg - self.start_deg
        angle = self.start_deg + d * (10 * u**3 - 15 * u**4 + 6 * u**5)
        rate = d / self.duration_s * (30 * u**2 - 60 * u**3 + 30 * u**4)
        accel = d / self.duration_s**2 * (60 * u - 180 * u**2 + 120 * u**3)
        jerk = d / self.duration_s**3 * (60 - 360 * u + 360 * u**2)
        return MotionSample(angle, rate, accel, jerk)
