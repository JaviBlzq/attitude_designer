from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .base import MotionSample, checked_times


@dataclass(frozen=True)
class HalfCosineProfile:
    """One zero-rate sinusoidal scan leg from one bound to the other."""

    start_deg: float
    end_deg: float
    duration_s: float

    @classmethod
    def constraints_driven(
        cls,
        start_deg: float,
        end_deg: float,
        max_rate_deg_s: float,
        max_accel_deg_s2: float,
        max_jerk_deg_s3: float,
    ) -> "HalfCosineProfile":
        distance = abs(end_deg - start_deg)
        if min(max_rate_deg_s, max_accel_deg_s2, max_jerk_deg_s3) <= 0:
            raise ValueError("Sinusoidal limits must be positive")
        duration = max(
            distance * np.pi / (2 * max_rate_deg_s),
            np.sqrt(distance * np.pi**2 / (2 * max_accel_deg_s2)),
            np.cbrt(distance * np.pi**3 / (2 * max_jerk_deg_s3)),
            1e-9,
        )
        return cls(start_deg, end_deg, float(duration))

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        t = checked_times(time_s, self.duration_s)
        distance = self.end_deg - self.start_deg
        omega = np.pi / self.duration_s
        angle = self.start_deg + 0.5 * distance * (1 - np.cos(omega * t))
        rate = 0.5 * distance * omega * np.sin(omega * t)
        accel = 0.5 * distance * omega**2 * np.cos(omega * t)
        jerk = -0.5 * distance * omega**3 * np.sin(omega * t)
        return MotionSample(angle, rate, accel, jerk)


@dataclass(frozen=True)
class SinusoidalProfile:
    min_deg: float
    max_deg: float
    period_s: float
    phase_deg: float = -90.0

    @property
    def duration_s(self) -> float:
        return self.period_s

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        if self.period_s <= 0 or self.max_deg <= self.min_deg:
            raise ValueError("Sinusoid requires a positive period and ordered bounds")
        t = np.asarray(time_s, dtype=float)
        center = (self.min_deg + self.max_deg) / 2
        amp = (self.max_deg - self.min_deg) / 2
        w = 2 * np.pi / self.period_s
        phase = np.deg2rad(self.phase_deg)
        x = w * t + phase
        return MotionSample(
            center + amp * np.sin(x),
            amp * w * np.cos(x),
            -amp * w * w * np.sin(x),
            -amp * w**3 * np.cos(x),
        )
