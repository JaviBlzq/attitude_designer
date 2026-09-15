"""Preliminary RSS pointing budget and user-defined jitter proxy."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from .config import JitterProxyConfig, PointingBudgetConfig
from .wheel import ReactionWheel


def pointing_budget(config: PointingBudgetConfig) -> dict[str, float]:
    user_sq = sum(float(value) ** 2 for value in config.user_terms_arcsec.values())
    pke = math.sqrt(
        config.star_tracker_arcsec**2
        + config.gyro_arcsec**2
        + config.alignment_arcsec**2
        + config.thermoelastic_arcsec**2
        + user_sq
    )
    pce = abs(config.control_arcsec)
    stability = abs(config.jitter_rms_arcsec)
    return {
        "pointing_knowledge_error_arcsec": pke,
        "pointing_control_error_arcsec": pce,
        "pointing_stability_arcsec": stability,
        "absolute_pointing_error_proxy_arcsec": math.sqrt(pke**2 + pce**2 + stability**2),
    }


def jitter_proxy(
    wheel_speed_rpm: NDArray[np.float64],
    wheel_torque_Nm: NDArray[np.float64],
    wheels: list[ReactionWheel],
    config: JitterProxyConfig,
) -> NDArray[np.float64]:
    """Return a user-defined preliminary proxy, not a flexible-body model."""
    if not config.enabled:
        return np.full(len(wheel_speed_rpm), config.base_jitter_arcsec)
    enabled = [index for index, wheel in enumerate(wheels) if wheel.enabled]
    speed_limits = np.asarray([wheels[index].max_speed_rpm for index in enabled])
    torque_limits = np.asarray([wheels[index].effective_max_torque_Nm for index in enabled])
    speed_fraction = np.max(np.abs(wheel_speed_rpm[:, enabled]) / speed_limits[None, :], axis=1)
    torque_fraction = np.max(np.abs(wheel_torque_Nm[:, enabled]) / torque_limits[None, :], axis=1)
    return (
        config.base_jitter_arcsec
        + config.speed_coefficient_arcsec * speed_fraction
        + config.torque_coefficient_arcsec * torque_fraction
    )
