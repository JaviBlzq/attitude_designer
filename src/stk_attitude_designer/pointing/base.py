"""Common pointing-law interface; future target tracking can implement it separately."""

from __future__ import annotations

from abc import ABC, abstractmethod

from numpy.typing import NDArray

from ..domain.orbit import OrbitStateSeries


class PointingLaw(ABC):
    """Return active Body-to-VVLH rotations on an existing mission timebase."""

    @abstractmethod
    def evaluate(self, orbit: OrbitStateSeries) -> NDArray:
        """Evaluate this law without creating a second timebase."""


# GroundTargetTrackingLaw is intentionally future architecture, not implemented in v4.
