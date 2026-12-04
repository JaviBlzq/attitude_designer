"""Manual and physics-based spacecraft disturbance torques."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

import numpy as np
from numpy.typing import NDArray

from ..geometry.wgs84 import WGS84_MU, _unit, _vector

if TYPE_CHECKING:
    from ..environment.space_environment import SpaceEnvironmentSample

SOLAR_PRESSURE_PA = 4.56e-6


@dataclass
class DisturbanceConfig:
    enabled: bool = False
    constant_Nm: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    sinusoidal_amplitude_Nm: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    period_s: float = 90.0
    phase_deg: float = 0.0
    mode: Literal["manual", "physics"] = "manual"
    residual_dipole_Am2: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    cd: float = 2.2
    cr: float = 1.3
    area_m2: float = 0.0
    cp_offset_m: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])


def disturbance_torque(
    time_s: NDArray[np.float64], config: DisturbanceConfig
) -> NDArray[np.float64]:
    if not config.enabled:
        return np.zeros((len(time_s), 3))
    constant = np.asarray(config.constant_Nm, dtype=float)
    amplitude = np.asarray(config.sinusoidal_amplitude_Nm, dtype=float)
    if (
        constant.shape != (3,)
        or amplitude.shape != (3,)
        or not np.all(np.isfinite(np.r_[constant, amplitude]))
    ):
        raise ValueError("Disturbance vectors must contain three finite values")
    if config.period_s <= 0:
        raise ValueError("Disturbance period must be positive")
    phase = 2 * np.pi * time_s / config.period_s + np.deg2rad(config.phase_deg)
    return constant[None, :] + np.sin(phase)[:, None] * amplitude[None, :]


def compute_physics_disturbance_torques(
    config: DisturbanceConfig,
    environment: SpaceEnvironmentSample,
    r_eci_m: NDArray[np.float64],
    r_eci_to_body: NDArray[np.float64],
    inertia_kg_m2: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Sum environmental torques about the center of mass, in body axes.

    Use a passive ECI-to-body rotation and the body inertia tensor. Drag and
    SRP use the configured effective area and body-frame center-of-pressure
    offset from the center of mass. SRP uses the nominal pressure at 1 AU.
    """
    if not config.enabled or config.mode != "physics":
        return np.zeros(3)

    rotation = np.asarray(r_eci_to_body, dtype=float)
    inertia = np.asarray(inertia_kg_m2, dtype=float)
    if (
        rotation.shape != (3, 3)
        or inertia.shape != (3, 3)
        or not np.all(np.isfinite(rotation))
        or not np.all(np.isfinite(inertia))
    ):
        raise ValueError("Body rotation and inertia must be finite 3-by-3 matrices")
    coefficients = np.array([config.cd, config.cr, config.area_m2])
    if not np.all(np.isfinite(coefficients)) or np.any(coefficients < 0):
        raise ValueError("Cd, Cr and effective area must be finite and nonnegative")

    radius = np.linalg.norm(r_eci_m)
    radial_body = rotation @ _unit(r_eci_m, "Spacecraft position")
    gravity_gradient = (3 * WGS84_MU / radius**3) * np.cross(radial_body, inertia @ radial_body)

    offset = _vector(config.cp_offset_m, "Center-of-pressure offset")
    relative = rotation @ environment.v_rel_eci_m_s
    drag_force = (
        -0.5
        * environment.air_density_kg_m3
        * config.cd
        * config.area_m2
        * np.linalg.norm(relative)
        * relative
    )
    solar_force = (
        -SOLAR_PRESSURE_PA
        * config.cr
        * config.area_m2
        * environment.shadow_fraction
        * (rotation @ environment.sun_dir_eci)
    )
    dipole = _vector(config.residual_dipole_Am2, "Residual magnetic dipole")
    magnetic = np.cross(dipole, rotation @ environment.b_field_eci_T)
    return (
        gravity_gradient + np.cross(offset, drag_force) + np.cross(offset, solar_force) + magnetic
    )
