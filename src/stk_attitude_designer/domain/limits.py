"""Configurable commanded-attitude limits."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class LimitSetting:
    enabled: bool
    value: float


@dataclass
class AttitudeLimits:
    max_abs_roll_deg: LimitSetting = field(default_factory=lambda: LimitSetting(False, 180.0))
    max_abs_pitch_deg: LimitSetting = field(default_factory=lambda: LimitSetting(False, 90.0))
    max_abs_yaw_deg: LimitSetting = field(default_factory=lambda: LimitSetting(False, 180.0))
    max_body_rate_deg_s: LimitSetting = field(default_factory=lambda: LimitSetting(True, 5.0))
    max_body_accel_deg_s2: LimitSetting = field(default_factory=lambda: LimitSetting(True, 1.0))
    max_body_jerk_deg_s3: LimitSetting = field(default_factory=lambda: LimitSetting(False, 1.0))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AttitudeLimits":
        obj = cls()
        for name in obj.__dataclass_fields__:
            if name in data:
                setattr(obj, name, LimitSetting(**data[name]))
        return obj
