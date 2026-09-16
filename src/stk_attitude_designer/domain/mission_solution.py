"""Typed mission-geometry results kept separate from attitude and ADCS outputs."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Tuple

import numpy as np
from numpy.typing import NDArray

from .orbit import OrbitStateSeries


class GeometrySeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass(frozen=True)
class GeometryEvent:
    time_s: float
    code: str
    message: str
    severity: GeometrySeverity = GeometrySeverity.WARNING


def immutable_float_array(value, shape, name, allow_nan=False):
    array = np.asarray(value, dtype=np.float64)
    valid = ~np.isinf(array) if allow_nan else np.isfinite(array)
    if array.shape != shape or not np.all(valid):
        raise ValueError(f"{name} must have shape {shape} and valid numeric values")
    return np.frombuffer(np.ascontiguousarray(array).tobytes(), dtype=np.float64).reshape(shape)


@dataclass(frozen=True)
class MissionGeometrySolution:
    """Sensor projection and ground motion on exactly the orbit timebase."""

    orbit: OrbitStateSeries
    body_to_vvlh: NDArray[np.float64]
    footprints: Tuple[object, ...]
    footprint_center_ecef_m: NDArray[np.float64]
    ground_velocity_ecef_m_s: NDArray[np.float64]
    ground_speed_m_s: NDArray[np.float64]
    ground_velocity_along_m_s: NDArray[np.float64]
    ground_velocity_cross_m_s: NDArray[np.float64]
    valid_center: NDArray[np.bool_]
    events: Tuple[GeometryEvent, ...] = ()

    def __post_init__(self) -> None:
        n = len(self.orbit.time_s)
        if len(self.footprints) != n:
            raise ValueError("Footprints must use the orbit timebase")
        for name, shape in (
            ("body_to_vvlh", (n, 3, 3)),
            ("footprint_center_ecef_m", (n, 3)),
            ("ground_velocity_ecef_m_s", (n, 3)),
            ("ground_speed_m_s", (n,)),
            ("ground_velocity_along_m_s", (n,)),
            ("ground_velocity_cross_m_s", (n,)),
        ):
            object.__setattr__(
                self, name, immutable_float_array(getattr(self, name), shape, name, allow_nan=True)
            )
        mask = np.asarray(self.valid_center, dtype=bool)
        if mask.shape != (n,):
            raise ValueError("valid_center must match the orbit timebase")
        object.__setattr__(
            self, "valid_center", np.frombuffer(mask.tobytes(), dtype=np.bool_).reshape((n,))
        )
        identity = self.body_to_vvlh @ np.swapaxes(self.body_to_vvlh, 1, 2)
        if not np.allclose(identity, np.eye(3), atol=1e-12, rtol=0):
            raise ValueError("Body-to-VVLH attitudes must be rotations")
