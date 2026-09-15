"""Preliminary spacecraft, wheel, and payload power proxy."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from .config import PowerProxyConfig
from .wheel import ReactionWheel


def power_proxy(
    time_s: NDArray[np.float64],
    wheel_speed_rpm: NDArray[np.float64],
    wheel_torque_Nm: NDArray[np.float64],
    wheels: list[ReactionWheel],
    payload_stable: NDArray[np.bool_],
    payload_active: NDArray[np.bool_],
    config: PowerProxyConfig,
) -> tuple[NDArray[np.float64], float]:
    if not config.enabled:
        return np.zeros(len(time_s)), 0.0
    idle = np.asarray([wheel.idle_power_W if wheel.enabled else 0.0 for wheel in wheels])
    speed_coeff = np.asarray(
        [wheel.speed_power_W_per_rpm if wheel.enabled else 0.0 for wheel in wheels]
    )
    torque_coeff = np.asarray(
        [wheel.torque_power_W_per_Nm if wheel.enabled else 0.0 for wheel in wheels]
    )
    wheel_power = np.sum(
        idle[None, :]
        + np.abs(wheel_speed_rpm) * speed_coeff[None, :]
        + np.abs(wheel_torque_Nm) * torque_coeff[None, :],
        axis=1,
    )
    payload_power = np.where(
        payload_active,
        config.payload_imaging_power_W,
        np.where(payload_stable, config.payload_standby_power_W, config.payload_off_power_W),
    )
    total = config.base_spacecraft_power_W + wheel_power + payload_power
    return total, float(np.trapezoid(total, time_s) / 3600.0)
