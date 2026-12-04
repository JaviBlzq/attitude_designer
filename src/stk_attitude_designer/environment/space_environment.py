"""Combine the environmental quantities needed by attitude disturbance models."""

from dataclasses import dataclass
from datetime import datetime

import numpy as np
from numpy.typing import NDArray

from ..geometry.frames import teme_to_ecef_matrix
from ..geometry.wgs84 import ecef_to_geodetic
from ..orbit.time_utils import datetime_to_julian_split
from .atmosphere import relative_velocity_eci_m_s, rho_kg_m3
from .magnetic_field import B_ecef_T
from .sun_eclipse import beta_angle_deg, shadow_fraction, sun_position_eci_m


@dataclass(frozen=True)
class SpaceEnvironmentSample:
    sun_dir_eci: NDArray[np.float64]
    shadow_fraction: float
    beta_angle_deg: float
    b_field_eci_T: NDArray[np.float64]
    b_field_ecef_T: NDArray[np.float64]
    air_density_kg_m3: float
    v_rel_eci_m_s: NDArray[np.float64]


@dataclass(frozen=True)
class SpaceEnvironmentModel:
    f107: float = 150.0

    def evaluate(
        self,
        epoch_utc: datetime,
        r_eci_m: NDArray[np.float64],
        v_eci_m: NDArray[np.float64],
        r_ecef_m: NDArray[np.float64],
    ) -> SpaceEnvironmentSample:
        sun_position = sun_position_eci_m(epoch_utc)
        solar_line = sun_position - r_eci_m
        solar_direction = solar_line / np.linalg.norm(solar_line)
        rotation = teme_to_ecef_matrix(*datetime_to_julian_split(epoch_utc))
        b_ecef = B_ecef_T(r_ecef_m, epoch_utc)
        _, _, altitude_m = ecef_to_geodetic(r_ecef_m)
        return SpaceEnvironmentSample(
            sun_dir_eci=solar_direction,
            shadow_fraction=shadow_fraction(r_eci_m, sun_position),
            beta_angle_deg=beta_angle_deg(r_eci_m, v_eci_m, sun_position),
            b_field_eci_T=rotation.T @ b_ecef,
            b_field_ecef_T=b_ecef,
            air_density_kg_m3=rho_kg_m3(altitude_m / 1000.0, self.f107),
            v_rel_eci_m_s=relative_velocity_eci_m_s(r_eci_m, v_eci_m),
        )
