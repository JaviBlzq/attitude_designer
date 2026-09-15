from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .base import MotionSample, checked_times


@dataclass(frozen=True)
class LinearProfile:
    start_deg: float
    end_deg: float
    duration_s: float

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        raw = np.asarray(time_s, dtype=float)
        t = checked_times(raw, self.duration_s)
        delta = self.end_deg - self.start_deg
        angle = self.start_deg + delta * t / self.duration_s
        rate = np.full_like(t, delta / self.duration_s)
        rate[(raw < -1e-12) | (raw > self.duration_s + 1e-12)] = 0.0
        zeros = np.zeros_like(t)
        return MotionSample(angle, rate, zeros, zeros, (0.0, self.duration_s))
