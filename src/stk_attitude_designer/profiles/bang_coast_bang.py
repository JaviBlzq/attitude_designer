"""Symmetric acceleration-limited trapezoidal/triangular velocity trajectory."""

from dataclasses import dataclass
import typing

import numpy as np
from numpy.typing import NDArray

from .base import MotionSample, checked_times


@dataclass(frozen=True)
class BangCoastBangProfile:
    start_deg: float
    end_deg: float
    max_rate_deg_s: float
    max_accel_deg_s2: float
    requested_duration_s: typing.Optional[float] = None

    def __post_init__(self) -> None:
        if self.max_rate_deg_s <= 0 or self.max_accel_deg_s2 <= 0:
            raise ValueError("Rate and acceleration limits must be positive")

    @property
    def phase_times(self) -> tuple[float, float, float]:
        d = abs(self.end_deg - self.start_deg)
        if d == 0:
            return 0.0, max(self.requested_duration_s or 0.0, 1e-9), 0.0
        critical = self.max_rate_deg_s**2 / self.max_accel_deg_s2
        if d <= critical:
            ta = np.sqrt(d / self.max_accel_deg_s2)
            tc = 0.0
        else:
            ta = self.max_rate_deg_s / self.max_accel_deg_s2
            tc = (d - critical) / self.max_rate_deg_s
        minimum = 2 * ta + tc
        requested = self.requested_duration_s
        if requested is not None:
            if requested + 1e-12 < minimum:
                raise ValueError(f"Requested duration {requested:g}s is below minimum {minimum:g}s")
            # Hold at the final angle for any deliberately longer duration.
            tc += requested - minimum
        return float(ta), float(tc), float(ta)

    @property
    def duration_s(self) -> float:
        return sum(self.phase_times)

    @property
    def reaches_max_rate(self) -> bool:
        d = abs(self.end_deg - self.start_deg)
        return d >= self.max_rate_deg_s**2 / self.max_accel_deg_s2 - 1e-12

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        t = checked_times(time_s, self.duration_s)
        d = abs(self.end_deg - self.start_deg)
        sign = np.sign(self.end_deg - self.start_deg)
        if d == 0:
            z = np.zeros_like(t)
            return MotionSample(np.full_like(t, self.start_deg), z, z, z)
        ta, _tc, _ = self.phase_times
        a = self.max_accel_deg_s2
        v = a * ta
        # requested extension is an end hold, not a coast beyond the target
        physical_tc = max(0.0, (d - a * ta * ta) / v) if v else 0.0
        t2 = ta + physical_tc
        physical_end = 2 * ta + physical_tc
        x = np.empty_like(t)
        rate = np.zeros_like(t)
        accel = np.zeros_like(t)
        m1 = t < ta
        m2 = (t >= ta) & (t < t2)
        m3 = (t >= t2) & (t < physical_end)
        m4 = t >= physical_end
        x[m1] = 0.5 * a * t[m1] ** 2
        rate[m1] = a * t[m1]
        accel[m1] = a
        x[m2] = 0.5 * a * ta**2 + v * (t[m2] - ta)
        rate[m2] = v
        td = t[m3] - t2
        x[m3] = 0.5 * a * ta**2 + v * physical_tc + v * td - 0.5 * a * td**2
        rate[m3] = v - a * td
        accel[m3] = -a
        x[m4] = d
        return MotionSample(
            self.start_deg + sign * x,
            sign * rate,
            sign * accel,
            np.zeros_like(t),
            (ta, t2, physical_end),
        )
