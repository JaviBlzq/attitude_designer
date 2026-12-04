"""Canonical preliminary-ADCS result shared by GUI, exports, and studies."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np
from numpy.typing import NDArray

from ..domain.solution import Severity
from .closed_loop.types import ClosedLoopResult


class AdcsEventType(str, Enum):
    WHEEL_TORQUE_LIMIT_APPROACH = "WheelTorqueLimitApproach"
    WHEEL_TORQUE_SATURATION = "WheelTorqueSaturation"
    WHEEL_SPEED_LIMIT_APPROACH = "WheelSpeedLimitApproach"
    WHEEL_SPEED_SATURATION = "WheelSpeedSaturation"
    WHEEL_MOMENTUM_LIMIT_APPROACH = "WheelMomentumLimitApproach"
    WHEEL_MOMENTUM_SATURATION = "WheelMomentumSaturation"
    MOMENTUM_UNLOAD = "MomentumUnload"
    POOR_CONDITIONING = "PoorAllocationConditioning"
    CONTROLLABILITY_LOSS = "ControllabilityLoss"
    PAYLOAD_CONSTRAINT = "PayloadConstraint"


@dataclass(frozen=True)
class AdcsEvent:
    type: AdcsEventType
    time_s: float
    message: str
    severity: Severity = Severity.WARNING
    wheel: str = ""
    value: float | None = None
    limit: float | None = None


@dataclass(frozen=True)
class AdcsSolution:
    time_s: NDArray[np.float64]
    body_torque_required_Nm: NDArray[np.float64]
    disturbance_torque_Nm: NDArray[np.float64]
    total_required_torque_Nm: NDArray[np.float64]
    wheel_torque_Nm: NDArray[np.float64]
    wheel_momentum_Nms: NDArray[np.float64]
    wheel_speed_rpm: NDArray[np.float64]
    torque_margin: NDArray[np.float64]
    momentum_margin: NDArray[np.float64]
    speed_margin: NDArray[np.float64]
    payload_stable: NDArray[np.bool_]
    payload_usable: NDArray[np.bool_]
    exposure_start_valid: NDArray[np.bool_]
    jitter_arcsec: NDArray[np.float64]
    total_power_W: NDArray[np.float64]
    desaturation_active: NDArray[np.bool_]
    unload_torque_Nms_s: NDArray[np.float64]
    off_nadir_deg: NDArray[np.float64]
    wheel_names: tuple[str, ...]
    usable_intervals: tuple[tuple[float, float], ...] = field(default_factory=tuple)
    exposure_intervals: tuple[tuple[float, float], ...] = field(default_factory=tuple)
    events: tuple[AdcsEvent, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    violations: tuple[AdcsEvent, ...] = field(default_factory=tuple)
    summary_metrics: dict[str, object] = field(default_factory=dict)
    environment_series: tuple = ()
    power_soc: dict | None = None
    keepout: dict | None = None
    closed_loop: ClosedLoopResult | None = None

    @property
    def has_errors(self) -> bool:
        return any(event.severity == Severity.ERROR for event in self.violations)

    def validate_arrays(self) -> None:
        n = len(self.time_s)
        m = len(self.wheel_names)
        vector3 = (
            self.body_torque_required_Nm,
            self.disturbance_torque_Nm,
            self.total_required_torque_Nm,
        )
        wheels = (
            self.wheel_torque_Nm,
            self.wheel_momentum_Nms,
            self.wheel_speed_rpm,
            self.torque_margin,
            self.momentum_margin,
            self.speed_margin,
            self.unload_torque_Nms_s,
        )
        one_d = (
            self.payload_stable,
            self.payload_usable,
            self.exposure_start_valid,
            self.jitter_arcsec,
            self.total_power_W,
            self.desaturation_active,
            self.off_nadir_deg,
        )
        if any(value.shape != (n, 3) for value in vector3):
            raise ValueError("ADCS body-vector array has an invalid shape")
        if any(value.shape != (n, m) for value in wheels):
            raise ValueError("ADCS wheel array has an invalid shape")
        if any(value.shape != (n,) for value in one_d):
            raise ValueError("ADCS scalar timeline has an invalid shape")
        numeric = (*vector3, *wheels, self.jitter_arcsec, self.total_power_W, self.off_nadir_deg)
        if any(not np.all(np.isfinite(value)) for value in numeric):
            raise ValueError("ADCS solution contains NaN or infinity")
