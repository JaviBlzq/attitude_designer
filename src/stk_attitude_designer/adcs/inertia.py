"""Spacecraft rigid-body mass, geometry, and inertia model."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Optional

import numpy as np
from numpy.typing import NDArray

SOLAR_YOKE_LENGTH_M = 0.06


class InertiaMode(str, Enum):
    MANUAL = "Manual"
    GEOMETRY = "Estimate From Geometry"


@dataclass
class SpacecraftGeometry:
    """Configurable geometric and mass properties for a new-space spacecraft.

    Serves as the single source of truth for both inertia estimation and the 3D model.
    """

    mass_kg: float = 100.0
    bus_x_m: float = 0.8
    bus_y_m: float = 0.6
    bus_z_m: float = 0.7
    solar_array_length_m: float = 0.8
    solar_array_width_m: float = 0.4
    solar_array_thickness_m: float = 0.02
    solar_array_mass_fraction: float = 0.12
    payload_aperture_diameter_m: float = 0.25
    payload_baffle_length_m: float = 0.35
    payload_boresight_axis: str = "+Z"

    def estimate_inertia(self) -> SpacecraftInertia:
        """Estimate rigid-body inertia tensor from mass and rectangular geometry."""
        return estimate_inertia_from_geometry(self)

    def validate(self) -> None:
        for name, value in asdict(self).items():
            if name == "payload_boresight_axis":
                if value not in ("+X", "-X", "+Y", "-Y", "+Z", "-Z"):
                    raise ValueError("Payload boresight must be a signed body axis")
            elif not np.isfinite(value):
                raise ValueError(f"Geometry {name} must be finite")
            elif name == "solar_array_mass_fraction":
                if not 0 <= value <= 0.5:
                    raise ValueError("Solar array mass fraction must be between 0 and 0.5")
            elif value <= 0:
                raise ValueError(f"Geometry {name} must be positive")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Optional[dict[str, Any]]) -> SpacecraftGeometry:
        if not data:
            return cls()
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class SpacecraftInertia:
    """Symmetric spacecraft inertia tensor in body axes, in kg·m²."""

    ixx_kgm2: float = 18.0
    iyy_kgm2: float = 15.0
    izz_kgm2: float = 12.0
    ixy_kgm2: float = 0.0
    ixz_kgm2: float = 0.0
    iyz_kgm2: float = 0.0

    def matrix(self) -> NDArray[np.float64]:
        matrix = np.array(
            [
                [self.ixx_kgm2, self.ixy_kgm2, self.ixz_kgm2],
                [self.ixy_kgm2, self.iyy_kgm2, self.iyz_kgm2],
                [self.ixz_kgm2, self.iyz_kgm2, self.izz_kgm2],
            ],
            dtype=float,
        )
        validate_inertia_matrix(matrix)
        return matrix


def estimate_inertia_from_geometry(geom: SpacecraftGeometry) -> SpacecraftInertia:
    """Estimate spacecraft inertia using rectangular prism bus and solar wings with parallel-axis theorem.

    Estimated inertia — preliminary rigid-body approximation.
    """
    geom.validate()
    mass = float(geom.mass_kg)
    sa_fraction = float(geom.solar_array_mass_fraction)
    sa_mass = mass * sa_fraction
    bus_mass = mass - sa_mass

    # Bus: rectangular prism (Lx, Ly, Lz) centered at origin
    lx, ly, lz = geom.bus_x_m, geom.bus_y_m, geom.bus_z_m
    ixx_bus = (bus_mass / 12.0) * (ly**2 + lz**2)
    iyy_bus = (bus_mass / 12.0) * (lx**2 + lz**2)
    izz_bus = (bus_mass / 12.0) * (lx**2 + ly**2)

    # Solar arrays: two deployable wings extending along +/- Y
    lp = geom.solar_array_length_m
    wp = geom.solar_array_width_m
    t = geom.solar_array_thickness_m
    wing_mass = sa_mass / 2.0
    dy = ly / 2.0 + SOLAR_YOKE_LENGTH_M + lp / 2.0

    # Parallel-axis theorem for two symmetric wings:
    ixx_sa = 2.0 * ((wing_mass / 12.0) * (lp**2 + t**2) + wing_mass * dy**2)
    iyy_sa = 2.0 * ((wing_mass / 12.0) * (t**2 + wp**2))
    izz_sa = 2.0 * ((wing_mass / 12.0) * (wp**2 + lp**2) + wing_mass * dy**2)

    return SpacecraftInertia(
        ixx_kgm2=float(ixx_bus + ixx_sa),
        iyy_kgm2=float(iyy_bus + iyy_sa),
        izz_kgm2=float(izz_bus + izz_sa),
        ixy_kgm2=0.0,
        ixz_kgm2=0.0,
        iyz_kgm2=0.0,
    )


def validate_inertia_matrix(matrix: NDArray[np.float64]) -> None:
    """Reject non-finite, asymmetric, or non-positive-definite inertia tensors."""
    value = np.asarray(matrix, dtype=float)
    if value.shape != (3, 3) or not np.all(np.isfinite(value)):
        raise ValueError("Inertia must be a finite 3 × 3 matrix")
    if not np.allclose(value, value.T, rtol=0, atol=1e-12):
        raise ValueError("Inertia matrix must be symmetric")
    try:
        np.linalg.cholesky(value)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Inertia matrix must be positive definite") from exc
