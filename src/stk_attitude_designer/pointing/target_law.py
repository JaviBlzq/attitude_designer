"""Two-vector constrained pointing in the orbital VVLH frame."""

from dataclasses import dataclass

import numpy as np

from ..geometry.wgs84 import geodetic_to_ecef
from .base import PointingLaw


def _basis(primary, secondary, clock_deg=0):
    def unit(v):
        v = np.asarray(v, float)
        norm = np.linalg.norm(v, axis=-1, keepdims=True)
        if not np.all(np.isfinite(norm) & (norm > 1e-12)):
            raise ValueError("Pointing constraints require independent nonzero vectors")
        return v / norm

    z = unit(primary)
    y = unit(np.cross(z, unit(secondary)))
    x = np.cross(y, z)
    clock = np.deg2rad(clock_deg)
    return np.stack(
        (x * np.cos(clock) + y * np.sin(clock), y * np.cos(clock) - x * np.sin(clock), z), axis=-1
    )


@dataclass
class GeodeticTargetPointingLaw(PointingLaw):
    latitude_deg: float
    longitude_deg: float
    altitude_m: float = 0
    boresight_body: tuple = (0, 0, 1)
    secondary_body: tuple = (1, 0, 0)
    reference_vvlh: tuple = (1, 0, 0)
    clock_angle_deg: float = 0

    def evaluate(self, orbit):
        target = geodetic_to_ecef(
            np.deg2rad(self.latitude_deg), np.deg2rad(self.longitude_deg), self.altitude_m
        )
        los = (orbit.r_ecef_to_vvlh @ (target - orbit.r_ecef_m)[..., None])[..., 0]
        return (
            _basis(los, self.reference_vvlh, self.clock_angle_deg)
            @ _basis(self.boresight_body, self.secondary_body).T
        )


@dataclass
class SunPointingLaw(PointingLaw):
    """Align the panel to a supplied Sun direction in VVLH on the orbit timebase."""

    sun_dir_vvlh: np.ndarray
    panel_normal_body: tuple = (0, 0, 1)
    secondary_body: tuple = (1, 0, 0)
    reference_vvlh: tuple = (1, 0, 0)

    def evaluate(self, orbit):
        sun = np.broadcast_to(self.sun_dir_vvlh, (len(orbit.time_s), 3))
        return (
            _basis(sun, self.reference_vvlh) @ _basis(self.panel_normal_body, self.secondary_body).T
        )
