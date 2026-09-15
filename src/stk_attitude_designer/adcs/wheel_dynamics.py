"""Reaction-wheel momentum and speed propagation."""

from __future__ import annotations

import typing

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import cumulative_trapezoid

from .config import DesaturationConfig
from .wheel import ReactionWheel


def integrate_wheel_states(
    time_s: NDArray[np.float64],
    wheel_torque_Nm: NDArray[np.float64],
    wheels: list[ReactionWheel],
    desaturation: typing.Optional[DesaturationConfig] = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.bool_], NDArray[np.float64]]:
    """Integrate dH/dt=tau on a strictly increasing, possibly nonuniform grid."""
    time = np.asarray(time_s, dtype=float)
    torque = np.asarray(wheel_torque_Nm, dtype=float)
    if time.ndim != 1 or len(time) < 2 or np.any(np.diff(time) <= 0):
        raise ValueError("Wheel integration requires a strictly increasing time array")
    if torque.shape != (len(time), len(wheels)):
        raise ValueError("Wheel torque shape does not match time and wheel counts")
    inertia = np.asarray([wheel.wheel_inertia_kgm2 for wheel in wheels])
    initial_rpm = np.asarray([wheel.initial_speed_rpm for wheel in wheels])
    initial_h = inertia * initial_rpm * (2.0 * np.pi / 60.0)
    momentum = initial_h + cumulative_trapezoid(torque, time, axis=0, initial=0.0)
    active = np.zeros(len(time), dtype=bool)
    unload = np.zeros_like(torque)

    cfg = desaturation or DesaturationConfig()
    if cfg.enabled:
        # State-dependent behavior is intentionally explicit and simple: once a
        # wheel crosses the threshold, external unloading moves its stored
        # momentum toward the configured target for a limited interval.
        momentum = np.empty_like(torque)
        momentum[0] = initial_h
        remaining = np.zeros(len(wheels))
        cooldown = np.zeros(len(wheels))
        limits = np.asarray([wheel.max_momentum_Nms for wheel in wheels])
        for k in range(1, len(time)):
            dt = time[k] - time[k - 1]
            cooldown = np.maximum(0.0, cooldown - dt)
            trigger = (
                (np.abs(momentum[k - 1]) >= cfg.threshold_fraction * limits)
                & (remaining <= 0)
                & (cooldown <= 0)
            )
            remaining[trigger] = cfg.unload_duration_s
            unloading = remaining > 0
            target = np.sign(momentum[k - 1]) * cfg.target_fraction * limits
            direction = -np.sign(momentum[k - 1] - target)
            unload[k, unloading] = direction[unloading] * cfg.unload_rate_Nms_s
            next_h = momentum[k - 1] + 0.5 * (torque[k - 1] + torque[k]) * dt
            next_h += unload[k] * dt
            crossed = unloading & ((next_h - target) * (momentum[k - 1] - target) <= 0)
            next_h[crossed] = target[crossed]
            remaining = np.maximum(0.0, remaining - dt)
            finished = crossed | (unloading & (remaining <= 0))
            cooldown[finished] = cfg.cooldown_s
            remaining[crossed] = 0.0
            momentum[k] = next_h
            active[k] = bool(np.any(unloading))

    speed_rpm = momentum / inertia[None, :] * (60.0 / (2.0 * np.pi))
    return momentum, speed_rpm, active, unload
