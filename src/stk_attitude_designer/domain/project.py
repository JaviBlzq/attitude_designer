"""Project-level configuration and aggregate model."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from math import isfinite
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..adcs.config import AdcsConfig


def _default_adcs():
    from ..adcs.config import AdcsConfig

    return AdcsConfig()


from .fmc import FMCConfig
from .limits import AttitudeLimits
from .maneuvers import Maneuver, maneuver_from_dict
from .orbit import OrbitDefinition
from .project_migration import CURRENT_SCHEMA_VERSION, migrate_project_dict
from .sensor import SensorDefinition


class ReferenceFrame(str, Enum):
    VVLH = "VVLH"
    J2000 = "J2000"
    ICRF = "ICRF"
    FIXED = "Fixed"
    CUSTOM = "Custom"


class ProgramMode(str, Enum):
    """Temporal composition contract used by the attitude engine."""

    LEGACY_ABSOLUTE = "Legacy Absolute Commands"
    SEQUENTIAL = "Sequential Attitude Program"


@dataclass(frozen=True)
class MissionGeometryConfig:
    """Explicit opt-in for the v4 orbit/sensor/FMC mission pipeline."""

    enabled: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise TypeError("Mission Geometry enabled must be boolean")

    def to_dict(self) -> dict[str, bool]:
        return {"enabled": self.enabled}

    @classmethod
    def from_dict(cls, data: Any) -> MissionGeometryConfig:
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise TypeError("mission_geometry must be an object")
        return cls(enabled=data.get("enabled", False))


@dataclass
class ProjectConfig:
    project_name: str = "Untitled"
    scenario_epoch_utc: str = "1 Jan 2026 00:00:00.000"
    duration_s: float = 120.0
    calculation_dt_s: float = 0.1
    central_body: str = "Earth"
    reference_frame: ReferenceFrame = ReferenceFrame.VVLH
    ypr_sequence: str = "321"
    preview_fps: int = 30
    export_format: str = "AttitudeTimeQuaternions"
    custom_stk_axes: str = ""
    interpolation_method: str = "Lagrange"
    interpolation_order: int = 1
    boresight_axis: str = "+Z"

    def validate(self) -> None:
        if not all(
            isfinite(value) for value in (self.duration_s, self.calculation_dt_s, self.preview_fps)
        ):
            raise ValueError("Duration, calculation step and preview FPS must be finite")
        if self.boresight_axis not in ("+X", "-X", "+Y", "-Y", "+Z", "-Z"):
            raise ValueError("Payload boresight must be a signed body axis")
        if self.duration_s <= 0 or self.calculation_dt_s <= 0:
            raise ValueError("Duration and calculation step must be positive")
        if self.ypr_sequence != "321":
            raise ValueError("Version 1 supports the STK YPR 321 sequence only")
        if self.preview_fps < 1:
            raise ValueError("Preview FPS must be positive")
        if not self.project_name.strip() or not self.central_body.strip():
            raise ValueError("Project name and central body cannot be empty")
        if any(x in self.custom_stk_axes for x in ("\r", "\n")):
            raise ValueError("STK CoordinateAxes must be a single line")
        if self.reference_frame == ReferenceFrame.CUSTOM and not self.custom_stk_axes.strip():
            raise ValueError("Custom STK reference axes are required")
        if self.export_format != "AttitudeTimeQuaternions":
            raise ValueError("Version 1 supports quaternion-only STK export")
        if self.interpolation_method != "Lagrange" or not 1 <= self.interpolation_order <= 20:
            raise ValueError("Quaternion export requires Lagrange interpolation and order 1–20")


@dataclass
class Project:
    config: ProjectConfig = field(default_factory=ProjectConfig)
    limits: AttitudeLimits = field(default_factory=AttitudeLimits)
    maneuvers: list[Maneuver] = field(default_factory=list)
    model_path: str = ""
    model_alignment_ypr_deg: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    adcs: AdcsConfig = field(default_factory=_default_adcs)
    program_mode: ProgramMode = ProgramMode.LEGACY_ABSOLUTE
    orbit: OrbitDefinition | None = None
    sensor: SensorDefinition | None = None
    fmc: FMCConfig | None = None
    mission_geometry: MissionGeometryConfig = field(default_factory=MissionGeometryConfig)
    external_input_warnings: list[str] = field(default_factory=list, repr=False, compare=False)

    def to_dict(self) -> dict[str, Any]:
        cfg = asdict(self.config)
        cfg["reference_frame"] = self.config.reference_frame.value
        result = {
            "format": "stk-attitude-designer-project",
            "version": 4,
            "schema_version": CURRENT_SCHEMA_VERSION,
            "config": cfg,
            "limits": self.limits.to_dict(),
            "maneuvers": [m.to_dict() for m in self.maneuvers],
            "model_path": self.model_path,
            "model_alignment_ypr_deg": self.model_alignment_ypr_deg,
            "adcs": self.adcs.to_dict(),
            "program_mode": self.program_mode.value,
            "mission_geometry": self.mission_geometry.to_dict(),
        }
        if self.orbit is not None:
            result["orbit"] = self.orbit.to_dict()
        if self.sensor is not None:
            result["sensor"] = self.sensor.to_dict()
        if self.fmc is not None:
            result["fmc"] = self.fmc.to_dict()
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Project:
        from ..adcs.config import AdcsConfig

        migrated, source_version = migrate_project_dict(data)
        cfg_data = dict(migrated["config"])
        cfg_data["reference_frame"] = ReferenceFrame(cfg_data["reference_frame"])
        return cls(
            config=ProjectConfig(**cfg_data),
            limits=AttitudeLimits.from_dict(migrated.get("limits", {})),
            maneuvers=[maneuver_from_dict(item) for item in migrated.get("maneuvers", [])],
            model_path=migrated.get("model_path", ""),
            model_alignment_ypr_deg=list(migrated.get("model_alignment_ypr_deg", [0, 0, 0])),
            adcs=AdcsConfig.from_dict(migrated.get("adcs")),
            program_mode=(
                ProgramMode(migrated.get("program_mode", ProgramMode.SEQUENTIAL.value))
                if source_version >= 4
                else ProgramMode.LEGACY_ABSOLUTE
            ),
            orbit=(OrbitDefinition.from_dict(migrated["orbit"]) if migrated.get("orbit") else None),
            sensor=(
                SensorDefinition.from_dict(migrated["sensor"]) if migrated.get("sensor") else None
            ),
            fmc=FMCConfig.from_dict(migrated["fmc"]) if migrated.get("fmc") else None,
            mission_geometry=MissionGeometryConfig.from_dict(migrated.get("mission_geometry")),
        )


def default_epoch() -> str:
    """Return a current UTC epoch formatted for STK."""
    now = datetime.now(timezone.utc)
    return f"{now.day} {now:%b %Y %H:%M:%S}.000"
