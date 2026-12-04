"""Persisted preliminary-ADCS configuration."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from enum import Enum
from typing import Any

from .._compat import compat_zip as zip
from .closed_loop.types import ClosedLoopConfig
from .disturbance import DisturbanceConfig
from .inertia import InertiaMode, SpacecraftGeometry, SpacecraftInertia
from .wheel import ReactionWheel
from .wheel_config import (
    WheelGeometry,
    custom_wheels,
    orthogonal_three_wheels,
    pyramid_four_wheels,
    tetrahedral_four_wheels,
)


class AnalysisFidelity(str, Enum):
    CLOSED_LOOP_AOCS = "closed_loop_aocs"
    KINEMATICS_ONLY = "Kinematics Only"
    PRELIMINARY_ADCS = "Preliminary ADCS"


class SettlingMode(str, Enum):
    FIXED = "Fixed Settling Time"
    THRESHOLD = "Rate/Acceleration Threshold"


@dataclass
class DesaturationConfig:
    enabled: bool = False
    threshold_fraction: float = 0.8
    target_fraction: float = 0.3
    unload_rate_Nms_s: float = 0.01
    unload_duration_s: float = 30.0
    cooldown_s: float = 60.0


@dataclass
class SettlingConfig:
    mode: SettlingMode = SettlingMode.FIXED
    fixed_time_s: float = 2.0
    rate_threshold_deg_s: float = 0.01
    accel_threshold_deg_s2: float = 0.005
    stable_window_s: float = 0.5


@dataclass
class PayloadConfig:
    enabled: bool = True
    max_off_nadir_deg: float = 35.0
    max_body_rate_deg_s: float = 0.1
    max_body_accel_deg_s2: float = 0.05
    max_jitter_arcsec: float = 5.0
    minimum_stable_duration_s: float = 0.5
    require_dwell: bool = False
    exposure_time_s: float = 1.0
    max_rate_during_exposure_deg_s: float = 0.05
    max_accel_during_exposure_deg_s2: float = 0.02


@dataclass
class PointingBudgetConfig:
    star_tracker_arcsec: float = 2.0
    gyro_arcsec: float = 1.0
    control_arcsec: float = 3.0
    alignment_arcsec: float = 2.0
    thermoelastic_arcsec: float = 1.0
    jitter_rms_arcsec: float = 1.0
    user_terms_arcsec: dict[str, float] = field(default_factory=dict)


@dataclass
class JitterProxyConfig:
    enabled: bool = False
    base_jitter_arcsec: float = 0.5
    speed_coefficient_arcsec: float = 1.0
    torque_coefficient_arcsec: float = 2.0


@dataclass
class PowerProxyConfig:
    enabled: bool = True
    base_spacecraft_power_W: float = 150.0
    payload_off_power_W: float = 0.0
    payload_standby_power_W: float = 20.0
    payload_imaging_power_W: float = 80.0


@dataclass
class AdcsConfig:
    fidelity: AnalysisFidelity = AnalysisFidelity.KINEMATICS_ONLY
    advanced_mode: bool = False
    spacecraft_mass_kg: float = 100.0
    inertia_mode: InertiaMode = InertiaMode.MANUAL
    geometry: SpacecraftGeometry = field(default_factory=SpacecraftGeometry)
    inertia: SpacecraftInertia = field(default_factory=SpacecraftInertia)
    wheels: list[ReactionWheel] = field(default_factory=pyramid_four_wheels)
    pyramid_cant_angle_deg: float = 54.735610317
    wheel_geometry: WheelGeometry = WheelGeometry.CUSTOM
    disturbance: DisturbanceConfig = field(default_factory=DisturbanceConfig)
    desaturation: DesaturationConfig = field(default_factory=DesaturationConfig)
    settling: SettlingConfig = field(default_factory=SettlingConfig)
    payload: PayloadConfig = field(default_factory=PayloadConfig)
    pointing: PointingBudgetConfig = field(default_factory=PointingBudgetConfig)
    jitter: JitterProxyConfig = field(default_factory=JitterProxyConfig)
    power: PowerProxyConfig = field(default_factory=PowerProxyConfig)
    warning_margin_fraction: float = 0.2
    strict_actuator_limits: bool = False
    vector_scale: float = 1.0
    vector_visibility: dict[str, bool] = field(
        default_factory=lambda: {
            "body_axes": True,
            "vvlh": True,
            "boresight": True,
            "nadir": True,
            "wheel_axes": True,
        }
    )

    closed_loop: ClosedLoopConfig = field(default_factory=ClosedLoopConfig)
    solar_panel_area_m2: float = 0.2
    solar_efficiency: float = 0.28
    battery_capacity_Wh: float = 40.0
    initial_soc: float = 0.85

    def __post_init__(self) -> None:
        self.wheel_geometry = WheelGeometry(self.wheel_geometry)
        if self.wheel_geometry == WheelGeometry.PYRAMID:
            self.set_pyramid_cant_angle(self.pyramid_cant_angle_deg)
        # ``spacecraft_mass_kg`` is retained as a compatibility alias.  Legacy
        # callers commonly pass only that scalar; otherwise geometry wins.
        default_mass = SpacecraftGeometry().mass_kg
        if self.geometry.mass_kg == default_mass and self.spacecraft_mass_kg != default_mass:
            self.geometry.mass_kg = self.spacecraft_mass_kg
        else:
            self.spacecraft_mass_kg = self.geometry.mass_kg

    def effective_inertia(self) -> SpacecraftInertia:
        """Return the active inertia tensor based on the selected inertia mode."""
        if self.inertia_mode == InertiaMode.GEOMETRY:
            return self.geometry.estimate_inertia()
        return self.inertia

    def set_wheel_geometry(self, geometry: WheelGeometry, *, axes=None) -> None:
        """Explicit preset selection replaces the assembly with generic wheels."""
        geometry = WheelGeometry(geometry)
        factories = {
            WheelGeometry.ORTHOGONAL: orthogonal_three_wheels,
            WheelGeometry.PYRAMID: lambda: pyramid_four_wheels(self.pyramid_cant_angle_deg),
            WheelGeometry.TETRAHEDRAL: tetrahedral_four_wheels,
            WheelGeometry.CUSTOM: lambda: custom_wheels(axes),
        }
        wheels = factories[geometry]()
        self.wheel_geometry = geometry
        self.wheels = wheels

    def set_pyramid_cant_angle(self, angle_deg: float) -> None:
        """Rebuild A while preserving wheel capabilities, biases and failures."""
        if self.wheel_geometry != WheelGeometry.PYRAMID or len(self.wheels) != 4:
            raise ValueError("Select the four-wheel pyramid before editing its cant")
        self.pyramid_cant_angle_deg = angle_deg

    def __setattr__(self, name, value):
        if (
            name == "pyramid_cant_angle_deg"
            and self.__dict__.get("wheel_geometry") == WheelGeometry.PYRAMID
        ):
            axes = pyramid_four_wheels(value)
            if len(self.wheels) != 4:
                raise ValueError("A pyramid must contain four configured wheels")
            self.wheels = [
                replace(wheel, axis=axis.axis)
                for wheel, axis in zip(self.wheels, axes, strict=True)
            ]
        super().__setattr__(name, value)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["closed_loop"]["inertia_kgm2"] = self.closed_loop.inertia_kgm2.tolist()
        data["closed_loop"]["sun_pointing_body_axis"] = list(
            self.closed_loop.sun_pointing_body_axis
        )
        data["fidelity"] = self.fidelity.value
        data["inertia_mode"] = self.inertia_mode.value
        data["wheel_geometry"] = self.wheel_geometry.value
        data["geometry"] = self.geometry.to_dict()
        data["spacecraft_mass_kg"] = self.geometry.mass_kg
        data["settling"]["mode"] = self.settling.mode.value
        for wheel, wheel_data in zip(self.wheels, data["wheels"], strict=True):
            wheel_data.pop("_unit_axis", None)
            wheel_data["axis"] = wheel.axis
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> AdcsConfig:
        if not data:
            return cls()
        value = dict(data)
        value["wheel_geometry"] = WheelGeometry(value.get("wheel_geometry", WheelGeometry.CUSTOM))
        value["fidelity"] = AnalysisFidelity(
            value.get("fidelity", AnalysisFidelity.KINEMATICS_ONLY)
        )
        if "inertia_mode" in value:
            value["inertia_mode"] = InertiaMode(value["inertia_mode"])
        if "geometry" in value and isinstance(value["geometry"], dict):
            value["geometry"] = SpacecraftGeometry.from_dict(value["geometry"])
            # Geometry is the source of truth from v4 onward.  Keep the old
            # scalar as a synchronized compatibility alias for v1–v3 readers.
            value["spacecraft_mass_kg"] = value["geometry"].mass_kg
        elif "spacecraft_mass_kg" in value:
            value["geometry"] = SpacecraftGeometry(mass_kg=value["spacecraft_mass_kg"])
        value["inertia"] = SpacecraftInertia(**value.get("inertia", {}))
        value["wheels"] = [ReactionWheel(**wheel) for wheel in value.get("wheels", [])]
        value["disturbance"] = DisturbanceConfig(**value.get("disturbance", {}))
        value["desaturation"] = DesaturationConfig(**value.get("desaturation", {}))
        settling = dict(value.get("settling", {}))
        settling["mode"] = SettlingMode(settling.get("mode", SettlingMode.FIXED))
        value["settling"] = SettlingConfig(**settling)
        value["payload"] = PayloadConfig(**value.get("payload", {}))
        value["pointing"] = PointingBudgetConfig(**value.get("pointing", {}))
        value["jitter"] = JitterProxyConfig(**value.get("jitter", {}))
        closed_loop_data = dict(value.get("closed_loop", {}))
        if "sun_pointing_body_axis" in closed_loop_data:
            closed_loop_data["sun_pointing_body_axis"] = tuple(
                float(v) for v in closed_loop_data["sun_pointing_body_axis"]
            )
        value["closed_loop"] = ClosedLoopConfig(**closed_loop_data)
        value["power"] = PowerProxyConfig(**value.get("power", {}))
        return cls(**value)
