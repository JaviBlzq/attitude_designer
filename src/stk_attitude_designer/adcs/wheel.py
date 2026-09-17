"""Reaction-wheel engineering model."""

from dataclasses import dataclass, field
import typing

import numpy as np
from numpy.typing import NDArray


@dataclass
class ReactionWheel:
    name: str
    axis: list[float]
    max_torque_Nm: float = 0.08
    max_momentum_Nms: float = 4.0
    max_speed_rpm: float = 6000.0
    wheel_inertia_kgm2: float = 0.001
    initial_speed_rpm: float = 0.0
    enabled: bool = True
    minimum_speed_rpm: typing.Optional[float] = None
    torque_derating_factor: float = 1.0
    allocation_weight: float = 1.0
    idle_power_W: float = 1.0
    speed_power_W_per_rpm: float = 0.0001
    torque_power_W_per_Nm: float = 20.0
    _unit_axis: NDArray[np.float64] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            value = getattr(self, name, None)
            if isinstance(value, (int, float)) and not np.isfinite(value):
                raise ValueError(f"{self.name}: {name} must be finite")
        vector = np.asarray(self.axis, dtype=float)
        if vector.shape != (3,) or not np.all(np.isfinite(vector)):
            raise ValueError(f"{self.name}: wheel axis must contain three finite values")
        norm = float(np.linalg.norm(vector))
        if norm < 1e-12:
            raise ValueError(f"{self.name}: wheel axis cannot be zero")
        self._unit_axis = vector / norm
        self.axis = self._unit_axis.tolist()
        if (
            min(
                self.max_torque_Nm,
                self.max_momentum_Nms,
                self.max_speed_rpm,
                self.wheel_inertia_kgm2,
                self.torque_derating_factor,
                self.allocation_weight,
            )
            <= 0
        ):
            raise ValueError(
                f"{self.name}: wheel capabilities, inertia, derating and weight must be positive"
            )

    @property
    def unit_axis(self) -> NDArray[np.float64]:
        # Wheels are mutable project inputs. Never reuse an axis cached before an
        # editor/custom-geometry change (including in-place list edits).
        vector = np.asarray(self.axis, dtype=float)
        if vector.shape != (3,) or not np.all(np.isfinite(vector)):
            raise ValueError(f"{self.name}: wheel axis must contain three finite values")
        norm = np.linalg.norm(vector)
        if norm < 1e-12:
            raise ValueError(f"{self.name}: wheel axis cannot be zero")
        return vector / norm

    @property
    def effective_max_torque_Nm(self) -> float:
        return self.max_torque_Nm * self.torque_derating_factor


GENERIC_WHEEL_LIBRARY = {
    "Generic Small Wheel": {
        "wheel_inertia_kgm2": 0.0002,
        "max_torque_Nm": 0.02,
        "max_momentum_Nms": 0.5,
        "max_speed_rpm": 6000.0,
    },
    "Generic Medium Wheel": {
        "wheel_inertia_kgm2": 0.001,
        "max_torque_Nm": 0.08,
        "max_momentum_Nms": 4.0,
        "max_speed_rpm": 6000.0,
    },
    "Generic High-Torque Wheel": {
        "wheel_inertia_kgm2": 0.005,
        "max_torque_Nm": 0.3,
        "max_momentum_Nms": 20.0,
        "max_speed_rpm": 8000.0,
    },
}
"""Generic engineering examples only — not vendor-qualified performance data."""
