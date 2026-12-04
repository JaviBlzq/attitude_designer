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
    *,
    sun_dir_body=None,
    eclipse_fraction=0.0,
    solar_panel_area_m2=0.0,
    panel_normal_body=(0.0, 0.0, 1.0),
    solar_efficiency=0.3,
    battery_capacity_Wh=None,
    initial_soc=1.0,
):
    """Return legacy load and energy, or a detail dictionary for solar/battery inputs.

    Net bus power is positive while charging. Low SoC means below 20 percent.
    """
    extended = (
        sun_dir_body is not None or battery_capacity_Wh is not None or solar_panel_area_m2 != 0
    )
    if not config.enabled and not extended:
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
    if not config.enabled:
        total = np.zeros(len(time_s))
    from scipy.integrate import trapezoid

    energy = float(trapezoid(total, time_s) / 3600)
    if not extended:
        return total, energy
    eclipse = np.broadcast_to(np.asarray(eclipse_fraction, float), total.shape)
    if not np.all((eclipse >= 0) & (eclipse <= 1)) or not 0 <= solar_efficiency <= 1:
        raise ValueError("Invalid eclipse fraction or solar efficiency")
    if not np.isfinite(solar_panel_area_m2) or solar_panel_area_m2 < 0:
        raise ValueError("Invalid panel area")
    generation = np.zeros_like(total)
    if solar_panel_area_m2:
        sun = np.broadcast_to(np.asarray(sun_dir_body, float), (len(total), 3))
        normal = np.asarray(panel_normal_body, float)
        norms = np.linalg.norm(sun, axis=1) * np.linalg.norm(normal)
        if normal.shape != (3,) or not np.all(np.isfinite(norms) & (norms > 0)):
            raise ValueError("Invalid Sun direction or panel normal")
        incidence = np.clip((sun @ normal) / norms, 0, 1)
        generation = 1361 * solar_panel_area_m2 * solar_efficiency * incidence * (1 - eclipse)
    net = generation - total
    result = {
        "total_power_W": total,
        "energy_Wh": energy,
        "solar_generation_W": generation,
        "net_bus_power_W": net,
    }
    if battery_capacity_Wh is not None:
        if (
            not np.isfinite(battery_capacity_Wh)
            or battery_capacity_Wh <= 0
            or not 0 <= initial_soc <= 1
        ):
            raise ValueError("Invalid capacity or initial SoC")
        soc = np.empty_like(net)
        soc[0] = initial_soc
        for i, dt in enumerate(np.diff(time_s)):
            soc[i + 1] = np.clip(
                soc[i] + (net[i] + net[i + 1]) * dt / (7200 * battery_capacity_Wh), 0, 1
            )
        minimum = float(soc.min())
        result.update(
            soc=soc,
            minimum_soc=minimum,
            depth_of_discharge=1 - minimum,
            BATTERY_SOC_LOW=minimum < 0.2,
        )
    return result
