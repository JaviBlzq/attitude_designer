"""Simple configurable disturbance-load model."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray


@dataclass
class DisturbanceConfig:
    enabled: bool = False
    constant_Nm: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    sinusoidal_amplitude_Nm: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    period_s: float = 90.0
    phase_deg: float = 0.0


def disturbance_torque(
    time_s: NDArray[np.float64], config: DisturbanceConfig
) -> NDArray[np.float64]:
    if not config.enabled:
        return np.zeros((len(time_s), 3))
    constant = np.asarray(config.constant_Nm, dtype=float)
    amplitude = np.asarray(config.sinusoidal_amplitude_Nm, dtype=float)
    if (
        constant.shape != (3,)
        or amplitude.shape != (3,)
        or not np.all(np.isfinite(np.r_[constant, amplitude]))
    ):
        raise ValueError("Disturbance vectors must contain three finite values")
    if config.period_s <= 0:
        raise ValueError("Disturbance period must be positive")
    phase = 2 * np.pi * time_s / config.period_s + np.deg2rad(config.phase_deg)
    return constant[None, :] + np.sin(phase)[:, None] * amplitude[None, :]
