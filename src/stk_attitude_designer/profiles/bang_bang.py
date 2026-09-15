from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from .bang_coast_bang import BangCoastBangProfile
from .base import MotionSample


@dataclass(frozen=True)
class BangBangProfile:
    start_deg: float
    end_deg: float
    max_accel_deg_s2: float

    @property
    def _delegate(self) -> BangCoastBangProfile:
        d = abs(self.end_deg - self.start_deg)
        peak = np.sqrt(max(d, 0) * self.max_accel_deg_s2)
        return BangCoastBangProfile(
            self.start_deg, self.end_deg, max(peak, 1e-12), self.max_accel_deg_s2
        )

    @property
    def duration_s(self) -> float:
        return self._delegate.duration_s

    def evaluate(self, time_s: NDArray[np.float64]) -> MotionSample:
        return self._delegate.evaluate(time_s)
