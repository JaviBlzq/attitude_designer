"""Project and physical-constraint validation."""

from __future__ import annotations

import numpy as np

from ..domain.limits import AttitudeLimits
from ..domain.solution import EngineeringEvent, EventType, Severity


def validate_constraints(
    time_s, roll, pitch, yaw, body_rate, body_accel, body_jerk, limits: AttitudeLimits
) -> list[EngineeringEvent]:
    results: list[EngineeringEvent] = []

    def check(signal, setting, quantity, magnitude=False):
        if not setting.enabled:
            return
        values = np.linalg.norm(signal, axis=1) if magnitude else np.abs(signal)
        flat_index = int(np.argmax(values))
        value = float(values.flat[flat_index])
        if value > setting.value + 1e-9:
            time_index = (
                flat_index if values.ndim == 1 else np.unravel_index(flat_index, values.shape)[0]
            )
            results.append(
                EngineeringEvent(
                    EventType.CONSTRAINT_VIOLATION,
                    float(time_s[time_index]),
                    f"{quantity} {value:.6g} exceeds {setting.value:.6g}",
                    Severity.WARNING,
                    quantity=quantity,
                    value=value,
                    limit=setting.value,
                )
            )

    check(roll, limits.max_abs_roll_deg, "|Roll|")
    check(pitch, limits.max_abs_pitch_deg, "|Pitch|")
    check(yaw, limits.max_abs_yaw_deg, "|Yaw|")
    check(body_rate, limits.max_body_rate_deg_s, "Body rate magnitude", True)
    check(body_accel, limits.max_body_accel_deg_s2, "Body acceleration magnitude", True)
    check(body_jerk, limits.max_body_jerk_deg_s3, "Body jerk magnitude", True)
    return results
