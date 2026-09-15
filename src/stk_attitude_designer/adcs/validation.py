"""Actuator-limit events and feasibility classification."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from ..domain.solution import Severity
from .solution import AdcsEvent, AdcsEventType
from .wheel import ReactionWheel


def _event_starts(mask: NDArray[np.bool_]) -> NDArray[np.int64]:
    return np.flatnonzero(mask & ~np.r_[False, mask[:-1]])


def actuator_events(
    time_s: NDArray[np.float64],
    wheel_torque_Nm: NDArray[np.float64],
    wheel_momentum_Nms: NDArray[np.float64],
    wheel_speed_rpm: NDArray[np.float64],
    wheels: list[ReactionWheel],
    warning_margin: float,
    strict: bool,
) -> tuple[tuple[AdcsEvent, ...], tuple[AdcsEvent, ...]]:
    events: list[AdcsEvent] = []
    violations: list[AdcsEvent] = []
    fields = (
        (
            wheel_torque_Nm,
            "effective_max_torque_Nm",
            AdcsEventType.WHEEL_TORQUE_LIMIT_APPROACH,
            AdcsEventType.WHEEL_TORQUE_SATURATION,
            "torque",
            "N*m",
        ),
        (
            wheel_speed_rpm,
            "max_speed_rpm",
            AdcsEventType.WHEEL_SPEED_LIMIT_APPROACH,
            AdcsEventType.WHEEL_SPEED_SATURATION,
            "speed",
            "rpm",
        ),
        (
            wheel_momentum_Nms,
            "max_momentum_Nms",
            AdcsEventType.WHEEL_MOMENTUM_LIMIT_APPROACH,
            AdcsEventType.WHEEL_MOMENTUM_SATURATION,
            "momentum",
            "N*m*s",
        ),
    )
    for values, limit_name, approach_type, saturation_type, label, unit in fields:
        for j, wheel in enumerate(wheels):
            if not wheel.enabled:
                continue
            limit = float(getattr(wheel, limit_name))
            ratio = np.abs(values[:, j]) / limit
            saturation = ratio > 1.0 + 1e-12
            approach = (ratio > 1.0 - warning_margin) & ~saturation
            for index in _event_starts(approach):
                events.append(
                    AdcsEvent(
                        approach_type,
                        float(time_s[index]),
                        f"{wheel.name} {label} margin below {warning_margin:.0%}",
                        Severity.WARNING,
                        wheel.name,
                        float(abs(values[index, j])),
                        limit,
                    )
                )
            for index in _event_starts(saturation):
                event = AdcsEvent(
                    saturation_type,
                    float(time_s[index]),
                    f"{wheel.name} {label} exceeds {limit:g} {unit}",
                    Severity.ERROR if strict else Severity.WARNING,
                    wheel.name,
                    float(abs(values[index, j])),
                    limit,
                )
                events.append(event)
                violations.append(event)
    return tuple(sorted(events, key=lambda e: e.time_s)), tuple(violations)


def limiting_constraint(
    torque_margin: NDArray[np.float64],
    speed_margin: NDArray[np.float64],
    momentum_margin: NDArray[np.float64],
    wheels: list[ReactionWheel],
) -> dict[str, object]:
    candidates = (
        ("Torque", torque_margin),
        ("Speed", speed_margin),
        ("Momentum", momentum_margin),
    )
    best_label = "None"
    best_margin = float("inf")
    best_wheel = ""
    for label, margins in candidates:
        for j, wheel in enumerate(wheels):
            if not wheel.enabled:
                continue
            value = float(np.min(margins[:, j]))
            if value < best_margin:
                best_label, best_margin, best_wheel = label, value, wheel.name
    return {"name": f"{best_wheel} {best_label}".strip(), "margin_fraction": best_margin}
