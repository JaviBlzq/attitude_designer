"""Reaction-wheel momentum and speed propagation."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import cumulative_trapezoid

from .config import DesaturationConfig
from .wheel import ReactionWheel


def _crossing_time(displacement, rate, slope):
    """First nonnegative root for linearly interpolated wheel torque."""
    if slope == 0:
        t = displacement / rate if rate else np.inf
        return t if t >= 0 else np.inf
    discriminant = rate * rate + 2 * slope * displacement
    if discriminant < 0:
        return np.inf
    q = -rate - np.copysign(np.sqrt(discriminant), rate)
    if q == 0:
        return 0.0
    return min((t for t in (q / slope, -2 * displacement / q) if t >= 0), default=np.inf)


def integrate_wheel_states(
    time_s: NDArray[np.float64],
    wheel_torque_Nm: NDArray[np.float64],
    wheels: list[ReactionWheel],
    desaturation: DesaturationConfig | None = None,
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
            for j, start_rate in enumerate(torque[k - 1]):
                slope = (torque[k, j] - start_rate) / dt
                h = momentum[k - 1, j]
                left = dt
                threshold = cfg.threshold_fraction * limits[j]
                while left > 0:
                    rate = start_rate + slope * (dt - left)
                    if cooldown[j] > 0:
                        step = min(left, cooldown[j])
                        cooldown[j] -= step
                    elif remaining[j] > 0:
                        target = np.copysign(cfg.target_fraction * limits[j], h)
                        external = -np.sign(h - target) * cfg.unload_rate_Nms_s
                        combined = rate + external
                        hit = _crossing_time(target - h, combined, slope)
                        step = min(left, remaining[j], hit)
                        unload[k, j] += external * step / dt
                        h += external * step
                        remaining[j] -= step
                        active[k] |= step > 0
                        if step == hit or remaining[j] == 0:
                            remaining[j] = 0
                            cooldown[j] = cfg.cooldown_s
                    elif abs(h) >= threshold:
                        if (
                            cfg.unload_duration_s <= 0
                            or cfg.target_fraction >= cfg.threshold_fraction
                        ):
                            raise ValueError("Invalid unload duration or target threshold")
                        remaining[j] = cfg.unload_duration_s
                        continue
                    else:
                        crossing = min(
                            _crossing_time(bound - h, rate, slope)
                            for bound in (-threshold, threshold)
                        )
                        step = min(left, crossing)
                        if step == crossing:
                            remaining[j] = cfg.unload_duration_s
                    h += (rate + 0.5 * slope * step) * step
                    left -= step
                momentum[k, j] = h

    speed_rpm = momentum / inertia[None, :] * (60.0 / (2.0 * np.pi))
    return momentum, speed_rpm, active, unload
