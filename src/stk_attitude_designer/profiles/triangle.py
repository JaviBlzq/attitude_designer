from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .base import MotionSample


@dataclass(frozen=True)
class TriangleProfile:
    min_deg: float
    max_deg: float
    period_s: float
    initial_direction: int = 1

    @property
    def duration_s(self) -> float:
        return self.period_s

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        if self.period_s <= 0 or self.max_deg <= self.min_deg:
            raise ValueError("Triangle requires a positive period and ordered bounds")
        t = np.asarray(time_s, dtype=float)
        phase = np.mod(t, self.period_s) / self.period_s
        span = self.max_deg - self.min_deg
        if self.initial_direction >= 0:
            angle = np.where(
                phase < 0.5,
                self.min_deg + 2 * span * phase,
                self.max_deg - 2 * span * (phase - 0.5),
            )
            rate = np.where(phase < 0.5, 2 * span / self.period_s, -2 * span / self.period_s)
        else:
            angle = np.where(
                phase < 0.5,
                self.max_deg - 2 * span * phase,
                self.min_deg + 2 * span * (phase - 0.5),
            )
            rate = np.where(phase < 0.5, -2 * span / self.period_s, 2 * span / self.period_s)
        # Acceleration is zero where defined; impulses are structured events, never spikes.
        zeros = np.zeros_like(t)
        tmax = float(np.max(t)) if t.size else 0.0
        reversals = tuple(
            np.arange(self.period_s / 2, tmax + self.period_s / 2, self.period_s / 2).tolist()
        )
        return MotionSample(angle, rate, zeros, zeros, reversals)
