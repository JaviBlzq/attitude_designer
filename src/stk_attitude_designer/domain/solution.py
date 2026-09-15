"""Canonical attitude result shared by all application outputs."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import typing

import numpy as np
from numpy.typing import NDArray


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class EventType(str, Enum):
    MANEUVER_START = "ManeuverStart"
    MANEUVER_END = "ManeuverEnd"
    SCAN_REVERSAL = "ScanReversal"
    DWELL_START = "DwellStart"
    DWELL_END = "DwellEnd"
    IDEAL_DISCONTINUITY = "IdealDiscontinuity"
    CONSTRAINT_VIOLATION = "ConstraintViolation"


@dataclass(frozen=True)
class EngineeringEvent:
    type: EventType
    time_s: float
    message: str
    severity: Severity = Severity.INFO
    maneuver: str = ""
    quantity: str = ""
    value: typing.Optional[float] = None
    limit: typing.Optional[float] = None


@dataclass(frozen=True)
class ResolvedSegment:
    maneuver_id: str
    axis: str
    start_s: float
    end_s: float
    entry_rate: float
    exit_rate: float
    entry_accel: float
    exit_accel: float


@dataclass(frozen=True)
class AttitudeSolution:
    time_s: NDArray[np.float64]
    roll_deg: NDArray[np.float64]
    pitch_deg: NDArray[np.float64]
    yaw_deg: NDArray[np.float64]
    quaternion_stk: NDArray[np.float64]
    ypr_rate_deg_s: NDArray[np.float64]
    ypr_accel_deg_s2: NDArray[np.float64]
    body_rate_deg_s: NDArray[np.float64]
    body_accel_deg_s2: NDArray[np.float64]
    body_jerk_deg_s3: NDArray[np.float64]
    events: tuple[EngineeringEvent, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    constraint_violations: tuple[EngineeringEvent, ...] = field(default_factory=tuple)
    resolved_segments: tuple[ResolvedSegment, ...] = field(default_factory=tuple)

    @property
    def has_errors(self) -> bool:
        return any(v.severity == Severity.ERROR for v in self.constraint_violations)

    def validate_arrays(self) -> None:
        n = len(self.time_s)
        one_d = (self.roll_deg, self.pitch_deg, self.yaw_deg)
        two_d = (
            self.quaternion_stk,
            self.ypr_rate_deg_s,
            self.ypr_accel_deg_s2,
            self.body_rate_deg_s,
            self.body_accel_deg_s2,
            self.body_jerk_deg_s3,
        )
        if n < 2 or any(a.shape != (n,) for a in one_d):
            raise ValueError("Invalid one-dimensional solution array shape")
        if self.quaternion_stk.shape != (n, 4) or any(a.shape != (n, 3) for a in two_d[1:]):
            raise ValueError("Invalid vector solution array shape")
        if not np.all(np.diff(self.time_s) > 0):
            raise ValueError("Solution times must be strictly increasing")
        if not all(np.all(np.isfinite(a)) for a in (self.time_s, *one_d, *two_d)):
            raise ValueError("Solution contains NaN or infinity")
        if not np.allclose(np.linalg.norm(self.quaternion_stk, axis=1), 1, atol=1e-8, rtol=0):
            raise ValueError("Solution quaternions must have unit norm")
