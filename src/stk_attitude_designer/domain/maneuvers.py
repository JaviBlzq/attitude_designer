"""Maneuver definitions persisted by the project format."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, ClassVar, Union
from uuid import uuid4


class Axis(str, Enum):
    ROLL = "Roll"
    PITCH = "Pitch"
    YAW = "Yaw"


class TimingMode(str, Enum):
    DURATION = "Duration driven"
    CONSTRAINT = "Constraint driven"


class RepeatMode(str, Enum):
    ENTIRE_SIMULATION = "Entire Simulation"
    CYCLES = "Number of Cycles"
    DURATION = "Duration"


class DefineBy(str, Enum):
    PERIOD = "Period"
    RATE = "Angular Rate"
    CONSTRAINTS = "Kinematic Constraints"


class InitialPosition(str, Enum):
    MINIMUM = "Minimum"
    CENTER = "Center"
    MAXIMUM = "Maximum"
    CUSTOM = "Custom"


class InitialDirection(str, Enum):
    INCREASING = "Increasing"
    DECREASING = "Decreasing"


class ProfileKind(str, Enum):
    LINEAR = "Linear ideal"
    TRIANGLE = "Triangle ideal"
    SINUSOIDAL = "Sinusoidal"
    BANG_BANG = "Bang-Bang"
    BCB = "Auto rate-limited"
    S_CURVE = "S-Curve"
    QUINTIC = "Quintic"


class HoldAttitudeSource(str, Enum):
    INCOMING = "Incoming attitude"
    EXPLICIT = "Explicit attitude"


@dataclass
class ManeuverBase:
    name: str
    start_time_s: float = 0.0
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid4().hex)
    type_name: ClassVar[str] = "base"

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["type"] = self.type_name
        for key, item in list(value.items()):
            if isinstance(item, Enum):
                value[key] = item.value
        return value


@dataclass
class HoldManeuver(ManeuverBase):
    duration_s: float = 10.0
    roll_deg: float = 0.0
    pitch_deg: float = 0.0
    yaw_deg: float = 0.0
    axes: list[str] = field(default_factory=lambda: ["Roll", "Pitch", "Yaw"])
    attitude_source: HoldAttitudeSource = HoldAttitudeSource.INCOMING
    type_name: ClassVar[str] = "hold"


@dataclass
class SlewManeuver(ManeuverBase):
    target_roll_deg: float = 0.0
    target_pitch_deg: float = 0.0
    target_yaw_deg: float = 0.0
    axes: list[str] = field(default_factory=lambda: ["Roll"])
    profile: ProfileKind = ProfileKind.S_CURVE
    timing_mode: TimingMode = TimingMode.CONSTRAINT
    duration_s: float = 10.0
    max_rate_deg_s: float = 1.0
    max_accel_deg_s2: float = 0.2
    max_jerk_deg_s3: float = 0.1
    synchronized_axes: bool = True
    type_name: ClassVar[str] = "slew"


@dataclass
class ScanManeuver(ManeuverBase):
    axis: Axis = Axis.ROLL
    min_angle_deg: float = -5.0
    max_angle_deg: float = 5.0
    duration_s: float = 60.0
    cycles: float = 3.0
    profile: ProfileKind = ProfileKind.SINUSOIDAL
    timing_mode: TimingMode = TimingMode.DURATION
    period_s: float = 20.0
    max_rate_deg_s: float = 1.0
    max_accel_deg_s2: float = 0.2
    max_jerk_deg_s3: float = 0.1
    dwell_at_min_s: float = 0.0
    dwell_at_max_s: float = 0.0
    initial_direction: int = 1
    phase_deg: float = -90.0
    repeat_mode: RepeatMode = RepeatMode.ENTIRE_SIMULATION
    define_by: DefineBy = DefineBy.PERIOD
    initial_position: InitialPosition = InitialPosition.MINIMUM
    custom_start_deg: float = 0.0
    type_name: ClassVar[str] = "scan"

    @property
    def excursion_deg(self) -> float:
        return abs(self.max_angle_deg - self.min_angle_deg)


@dataclass
class CustomManeuver(ManeuverBase):
    csv_path: str = ""
    duration_s: float = 10.0
    axes: list[str] = field(default_factory=lambda: ["Roll", "Pitch", "Yaw"])
    csv_mtime_ns: int | None = None
    csv_size_bytes: int | None = None
    type_name: ClassVar[str] = "custom"


Maneuver = Union[HoldManeuver, SlewManeuver, ScanManeuver, CustomManeuver]


def _normalize_profile_kind(val: Any) -> ProfileKind:
    if isinstance(val, ProfileKind):
        return val
    s = str(val).strip().lower()
    for kind in ProfileKind:
        if kind.value.lower() == s or kind.name.lower() == s:
            return kind
    if "linear" in s:
        return ProfileKind.LINEAR
    if "triang" in s:
        return ProfileKind.TRIANGLE
    if "sin" in s:
        return ProfileKind.SINUSOIDAL
    if "curve" in s:
        return ProfileKind.S_CURVE
    if "quint" in s:
        return ProfileKind.QUINTIC
    if "bang-bang" in s or "bang_bang" in s:
        return ProfileKind.BANG_BANG
    if "rate" in s or "bcb" in s:
        return ProfileKind.BCB
    return ProfileKind(val)


def _normalize_timing_mode(val: Any) -> TimingMode:
    if isinstance(val, TimingMode):
        return val
    s = str(val).strip().lower()
    for mode in TimingMode:
        if mode.value.lower() == s or mode.name.lower() == s:
            return mode
    if "duration" in s:
        return TimingMode.DURATION
    if "constraint" in s:
        return TimingMode.CONSTRAINT
    return TimingMode(val)


def _normalize_axis(val: Any) -> Axis:
    if isinstance(val, Axis):
        return val
    s = str(val).strip().lower()
    for a in Axis:
        if a.value.lower() == s or a.name.lower() == s:
            return a
    return Axis(val)


def maneuver_from_dict(data: dict[str, Any]) -> Maneuver:
    value = dict(data)
    kind = value.pop("type")
    classes = {
        "hold": HoldManeuver,
        "slew": SlewManeuver,
        "scan": ScanManeuver,
        "custom": CustomManeuver,
    }
    if kind not in classes:
        raise ValueError(f"Unknown maneuver type: {kind}")
    if "profile" in value:
        value["profile"] = _normalize_profile_kind(value["profile"])
    if "timing_mode" in value:
        value["timing_mode"] = _normalize_timing_mode(value["timing_mode"])
    if kind == "hold" and "attitude_source" in value:
        raw_source = value["attitude_source"]
        value["attitude_source"] = (
            raw_source
            if isinstance(raw_source, HoldAttitudeSource)
            else HoldAttitudeSource(raw_source)
        )
    if kind == "scan":
        value["axis"] = _normalize_axis(value["axis"])
        if "repeat_mode" in value:
            val_rm = value["repeat_mode"]
            if isinstance(val_rm, RepeatMode):
                value["repeat_mode"] = val_rm
            else:
                s_rm = str(val_rm).strip().lower()
                matched_rm = None
                for rm in RepeatMode:
                    if rm.value.lower() == s_rm or rm.name.lower() == s_rm:
                        matched_rm = rm
                        break
                value["repeat_mode"] = matched_rm or RepeatMode.DURATION
        else:
            value["repeat_mode"] = (
                RepeatMode.CYCLES if value.get("cycles", 0) > 0 else RepeatMode.DURATION
            )
        if "define_by" in value:
            val_db = value["define_by"]
            if isinstance(val_db, DefineBy):
                value["define_by"] = val_db
            else:
                s_db = str(val_db).strip().lower()
                matched_db = None
                for db in DefineBy:
                    if db.value.lower() == s_db or db.name.lower() == s_db:
                        matched_db = db
                        break
                value["define_by"] = matched_db or DefineBy.PERIOD
        else:
            if value.get("timing_mode") == TimingMode.CONSTRAINT:
                value["define_by"] = DefineBy.CONSTRAINTS
            else:
                value["define_by"] = DefineBy.PERIOD
        if "initial_position" in value:
            val_ip = value["initial_position"]
            if isinstance(val_ip, InitialPosition):
                value["initial_position"] = val_ip
            else:
                s_ip = str(val_ip).strip().lower()
                matched_ip = None
                for ip in InitialPosition:
                    if ip.value.lower() == s_ip or ip.name.lower() == s_ip:
                        matched_ip = ip
                        break
                value["initial_position"] = matched_ip or InitialPosition.MINIMUM
        else:
            value["initial_position"] = (
                InitialPosition.MINIMUM
                if value.get("initial_direction", 1) >= 0
                else InitialPosition.MAXIMUM
            )
    return classes[kind](**value)
