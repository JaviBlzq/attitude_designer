"""Forward Motion Compensation configuration and diagnostic solution models."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .mission_solution import GeometryEvent, MissionGeometrySolution, immutable_float_array


class FMCMode(str, Enum):
    OFF = "off"
    SLOWDOWN = "slowdown"
    SLOWDOWN_FACTOR = "slowdown"  # noqa: PIE796 - compatibility alias
    GROUND_LOCK = "ground_lock"


class GeometryFeasibility(str, Enum):
    PASS = "PASS"
    WARNING = "WARNING"
    FAIL = "FAIL"


@dataclass(frozen=True)
class FMCConfig:
    enabled: bool = True
    mode: FMCMode = FMCMode.SLOWDOWN
    slowdown_factor: float = 0.70
    start_time_s: float = 10.0
    end_time_s: float = 40.0
    transition_time_s: float = 3.0
    max_off_nadir_deg: float = 30.0
    point_tolerance_m: float = 0.05

    def __post_init__(self) -> None:
        if not isinstance(self.mode, FMCMode):
            raise TypeError("FMC mode must be an FMCMode value")
        values = np.array(
            [
                self.slowdown_factor,
                self.start_time_s,
                self.end_time_s,
                self.transition_time_s,
                self.max_off_nadir_deg,
                self.point_tolerance_m,
            ]
        )
        if not np.all(np.isfinite(values)):
            raise ValueError("FMC parameters must be finite")
        if not 0.0 <= self.slowdown_factor <= 1.0:
            raise ValueError("FMC slowdown factor must lie in [0, 1]")
        if self.start_time_s < 0 or self.end_time_s <= self.start_time_s:
            raise ValueError("FMC window must satisfy 0 <= start < end")
        if self.transition_time_s <= 0 or 2 * self.transition_time_s > (
            self.end_time_s - self.start_time_s
        ):
            raise ValueError("FMC transition must be positive and fit twice in its window")
        if self.max_off_nadir_deg <= 0 or self.point_tolerance_m <= 0:
            raise ValueError("FMC angle and point tolerances must be positive")

    @property
    def target_slowdown(self) -> float:
        if not self.enabled or self.mode == FMCMode.OFF:
            return 0.0
        if self.mode == FMCMode.GROUND_LOCK:
            return 1.0
        return self.slowdown_factor

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "mode": self.mode.value,
            "slowdown_factor": self.slowdown_factor,
            "start_time_s": self.start_time_s,
            "end_time_s": self.end_time_s,
            "transition_time_s": self.transition_time_s,
            "max_off_nadir_deg": self.max_off_nadir_deg,
            "point_tolerance_m": self.point_tolerance_m,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> FMCConfig:
        values = dict(data)
        raw_mode = values.get("mode", "off")
        if raw_mode == "slowdown_factor":
            raw_mode = FMCMode.SLOWDOWN.value
        values["mode"] = FMCMode(raw_mode)
        return cls(**values)


@dataclass(frozen=True)
class FMCResult:
    config: FMCConfig
    geometry_feasibility: GeometryFeasibility
    nominal_geometry: MissionGeometrySolution
    final_geometry: MissionGeometrySolution
    final_body_to_vvlh: NDArray[np.float64]
    correction_body: NDArray[np.float64]
    effective_slowdown: NDArray[np.float64]
    desired_ground_ecef_m: NDArray[np.float64]
    desired_ground_velocity_ecef_m_s: NDArray[np.float64]
    nominal_ground_speed_m_s: NDArray[np.float64]
    desired_ground_speed_m_s: NDArray[np.float64]
    achieved_ground_speed_m_s: NDArray[np.float64]
    residual_ground_speed_m_s: NDArray[np.float64]
    nominal_along_speed_m_s: NDArray[np.float64]
    desired_along_speed_m_s: NDArray[np.float64]
    achieved_along_speed_m_s: NDArray[np.float64]
    nominal_body_rate_rad_s: NDArray[np.float64]
    nominal_body_accel_rad_s2: NDArray[np.float64]
    body_rate_rad_s: NDArray[np.float64]
    body_accel_rad_s2: NDArray[np.float64]
    lock_point_ecef_m: NDArray[np.float64] | None = None
    events: tuple[GeometryEvent, ...] = ()

    def __post_init__(self) -> None:
        n = len(self.nominal_geometry.orbit.time_s)
        for name, shape in (
            ("final_body_to_vvlh", (n, 3, 3)),
            ("correction_body", (n, 3, 3)),
            ("effective_slowdown", (n,)),
            ("desired_ground_ecef_m", (n, 3)),
            ("desired_ground_velocity_ecef_m_s", (n, 3)),
            ("nominal_ground_speed_m_s", (n,)),
            ("desired_ground_speed_m_s", (n,)),
            ("achieved_ground_speed_m_s", (n,)),
            ("residual_ground_speed_m_s", (n,)),
            ("nominal_along_speed_m_s", (n,)),
            ("desired_along_speed_m_s", (n,)),
            ("achieved_along_speed_m_s", (n,)),
            ("nominal_body_rate_rad_s", (n, 3)),
            ("nominal_body_accel_rad_s2", (n, 3)),
            ("body_rate_rad_s", (n, 3)),
            ("body_accel_rad_s2", (n, 3)),
        ):
            object.__setattr__(
                self,
                name,
                immutable_float_array(getattr(self, name), shape, name, allow_nan=True),
            )
        if self.lock_point_ecef_m is not None:
            object.__setattr__(
                self,
                "lock_point_ecef_m",
                immutable_float_array(self.lock_point_ecef_m, (3,), "lock point"),
            )
