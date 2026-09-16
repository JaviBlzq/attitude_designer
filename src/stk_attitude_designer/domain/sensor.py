"""Physical optical sensor definition independent from attitude and rendering."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Tuple

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation


class SensorGeometryType(str, Enum):
    RECTANGULAR = "rectangular"
    CONICAL = "conical"


@dataclass(frozen=True)
class SensorDefinition:
    name: str = "Primary Optical Payload"
    enabled: bool = True
    sensor_type: SensorGeometryType = SensorGeometryType.RECTANGULAR
    boresight_axis: str = "+Z"
    fov_cross_track_deg: float = 1.5
    fov_along_track_deg: float = 0.5
    cone_half_angle_deg: float = 5.0
    conical_resolution: int = 32
    mount_roll_deg: float = 0.0
    mount_pitch_deg: float = 0.0
    mount_yaw_deg: float = 0.0
    mount_offset_m: Tuple[float, float, float] = (0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        values = np.array(
            [
                self.fov_cross_track_deg,
                self.fov_along_track_deg,
                self.cone_half_angle_deg,
                self.mount_roll_deg,
                self.mount_pitch_deg,
                self.mount_yaw_deg,
                *self.mount_offset_m,
            ],
            dtype=float,
        )
        if not self.name.strip() or not np.all(np.isfinite(values)):
            raise ValueError("Sensor name and numeric fields must be valid and finite")
        if self.boresight_axis != "+Z":
            raise ValueError("v4 mission geometry defines sensor boresight as +Z")
        if not 0.01 <= self.fov_cross_track_deg < 180.0:
            raise ValueError("Cross-track FOV must lie in [0.01, 180) degrees")
        if not 0.01 <= self.fov_along_track_deg < 180.0:
            raise ValueError("Along-track FOV must lie in [0.01, 180) degrees")
        if not 0.005 <= self.cone_half_angle_deg < 90.0:
            raise ValueError("Cone half-angle must lie in [0.005, 90) degrees")
        if self.conical_resolution < 16:
            raise ValueError("Conical footprints require at least 16 boundary rays")
        if len(self.mount_offset_m) != 3:
            raise ValueError("Mounting offset must contain three body-frame coordinates")

    @property
    def r_sensor_to_body(self) -> NDArray[np.float64]:
        """Active Sensor-to-Body matrix using existing extrinsic STK YPR 321 signs."""
        return Rotation.from_euler(
            "zyx", [self.mount_yaw_deg, self.mount_pitch_deg, self.mount_roll_deg], degrees=True
        ).as_matrix()

    def generate_sensor_rays(self) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Return +Z boresight and ordered boundary rays in the Sensor frame.

        Under identity mounting Sensor X=along-track and Sensor Y=cross-track,
        per P3-01. Rectangular order is (+along,+cross), (-along,+cross),
        (-along,-cross), (+along,-cross), a consistent winding around +Z.
        """
        boresight = np.array([0.0, 0.0, 1.0])
        if self.sensor_type == SensorGeometryType.RECTANGULAR:
            along = np.tan(np.deg2rad(self.fov_along_track_deg / 2.0))
            cross = np.tan(np.deg2rad(self.fov_cross_track_deg / 2.0))
            boundary = np.array(
                [[along, cross, 1], [-along, cross, 1], [-along, -cross, 1], [along, -cross, 1]],
                dtype=float,
            )
            boundary /= np.linalg.norm(boundary, axis=1)[:, None]
            return boresight, boundary
        angles = np.linspace(0.0, 2.0 * np.pi, self.conical_resolution, endpoint=False)
        gamma = np.deg2rad(self.cone_half_angle_deg)
        boundary = np.column_stack(
            (
                np.sin(gamma) * np.cos(angles),
                np.sin(gamma) * np.sin(angles),
                np.full_like(angles, np.cos(gamma)),
            )
        )
        return boresight, boundary

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "enabled": self.enabled,
            "sensor_type": self.sensor_type.value,
            "boresight_axis": self.boresight_axis,
            "fov_cross_track_deg": self.fov_cross_track_deg,
            "fov_along_track_deg": self.fov_along_track_deg,
            "cone_half_angle_deg": self.cone_half_angle_deg,
            "conical_resolution": self.conical_resolution,
            "mount_roll_deg": self.mount_roll_deg,
            "mount_pitch_deg": self.mount_pitch_deg,
            "mount_yaw_deg": self.mount_yaw_deg,
            "mount_offset_m": list(self.mount_offset_m),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SensorDefinition:
        values = dict(data)
        values["sensor_type"] = SensorGeometryType(values.get("sensor_type", "rectangular"))
        values["mount_offset_m"] = tuple(values.get("mount_offset_m", (0, 0, 0)))
        return cls(**values)
