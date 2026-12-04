"""Sensor-to-ECEF ray chain and WGS84 footprint projection."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
from typing import Optional, Tuple

import numpy as np
from numpy.typing import NDArray
from scipy.spatial.transform import Rotation

from ..domain.mission_solution import GeometryEvent, GeometrySeverity, MissionGeometrySolution
from ..domain.orbit import OrbitStateSeries
from ..domain.sensor import SensorDefinition, SensorGeometryType
from ..domain.solution import AttitudeSolution
from .ground_track import ground_motion_from_centers
from .wgs84 import GroundIntersection, WGS84_A, intersect_ray_wgs84, intersect_rays_wgs84


class FootprintStatus(str, Enum):
    VALID = "VALID"
    PARTIAL = "PARTIAL"
    NO_INTERSECTION = "NO_INTERSECTION"
    DISABLED = "DISABLED"


def _immutable_2d(value, columns, name):
    array = np.asarray(value, dtype=float)
    if array.shape != (len(array), columns) or not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must be a finite N x {columns} array")
    return np.frombuffer(np.ascontiguousarray(array).tobytes(), dtype=np.float64).reshape(
        array.shape
    )


@dataclass(frozen=True)
class InstantaneousFootprint:
    time_s: float
    status: FootprintStatus
    sensor_origin_ecef_m: NDArray[np.float64]
    boresight_ray_ecef: NDArray[np.float64]
    center: Optional[GroundIntersection]
    boundary_ecef_m: NDArray[np.float64]
    boundary_lat_lon_deg: NDArray[np.float64]
    valid_boundary_count: int
    swath_width_km: float = np.nan
    along_track_length_km: float = np.nan
    area_km2: float = np.nan

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "sensor_origin_ecef_m",
            _immutable_2d(np.asarray(self.sensor_origin_ecef_m)[None, :], 3, "Sensor origin")[0],
        )
        object.__setattr__(
            self,
            "boresight_ray_ecef",
            _immutable_2d(np.asarray(self.boresight_ray_ecef)[None, :], 3, "Boresight ray")[0],
        )
        object.__setattr__(
            self, "boundary_ecef_m", _immutable_2d(self.boundary_ecef_m, 3, "Footprint boundary")
        )
        object.__setattr__(
            self,
            "boundary_lat_lon_deg",
            _immutable_2d(self.boundary_lat_lon_deg, 2, "Footprint latitude/longitude"),
        )
        if self.status != FootprintStatus.VALID and len(self.boundary_ecef_m):
            raise ValueError("Invalid or partial geometry must not expose a polygon")

    @property
    def boundary_lon_unwrapped_deg(self) -> NDArray[np.float64]:
        if len(self.boundary_lat_lon_deg) == 0:
            return np.empty(0)
        return np.rad2deg(np.unwrap(np.deg2rad(self.boundary_lat_lon_deg[:, 1])))


def _central_distance_km(first: NDArray[np.float64], second: NDArray[np.float64]) -> float:
    a = first / np.linalg.norm(first)
    b = second / np.linalg.norm(second)
    angle = np.arctan2(np.linalg.norm(np.cross(a, b)), np.dot(a, b))
    return float(WGS84_A * angle / 1000.0)


def _polygon_area_km2(vertices: NDArray[np.float64]) -> float:
    """Triangulated central-surface area using Doc 07's a*sigma metric."""
    unit = vertices / np.linalg.norm(vertices, axis=1)[:, None]
    first = unit[0]
    area = 0.0
    for index in range(1, len(unit) - 1):
        b, c = unit[index], unit[index + 1]
        numerator = abs(np.dot(first, np.cross(b, c)))
        denominator = 1.0 + np.dot(first, b) + np.dot(b, c) + np.dot(c, first)
        area += 2.0 * np.arctan2(numerator, denominator)
    return float(area * (WGS84_A / 1000.0) ** 2)


def _metrics(sensor: SensorDefinition, vertices: NDArray[np.float64]) -> Tuple[float, float, float]:
    if sensor.sensor_type == SensorGeometryType.RECTANGULAR:
        positive_cross = (vertices[0] + vertices[1]) / 2
        negative_cross = (vertices[2] + vertices[3]) / 2
        positive_along = (vertices[0] + vertices[3]) / 2
        negative_along = (vertices[1] + vertices[2]) / 2
        swath = _central_distance_km(positive_cross, negative_cross)
        along = _central_distance_km(positive_along, negative_along)
    else:
        half = len(vertices) // 2
        diameters = [
            _central_distance_km(vertices[index], vertices[(index + half) % len(vertices)])
            for index in range(half)
        ]
        swath = along = max(diameters)
    return swath, along, _polygon_area_km2(vertices)


def _central_distance_batch(
    first: NDArray[np.float64], second: NDArray[np.float64]
) -> NDArray[np.float64]:
    first_unit = first / np.sqrt(np.sum(first * first, axis=-1))[..., None]
    second_unit = second / np.sqrt(np.sum(second * second, axis=-1))[..., None]
    cross_norm = np.sqrt(np.sum(np.cross(first_unit, second_unit) ** 2, axis=-1))
    angle = np.arctan2(cross_norm, np.sum(first_unit * second_unit, axis=-1))
    return WGS84_A * angle / 1000.0


def _batch_metrics(
    sensor: SensorDefinition,
    vertices: NDArray[np.float64],
    valid_polygon: NDArray[np.bool_],
) -> Tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Compute footprint metrics in batches while preserving boundary order."""
    count = len(vertices)
    swath = np.full(count, np.nan)
    along = np.full(count, np.nan)
    area = np.full(count, np.nan)
    indices = np.flatnonzero(valid_polygon)
    if not len(indices):
        return swath, along, area
    selected = vertices[indices]
    unit = selected / np.sqrt(np.sum(selected * selected, axis=-1))[..., None]
    if sensor.sensor_type == SensorGeometryType.RECTANGULAR:
        positive_cross = (selected[:, 0] + selected[:, 1]) / 2.0
        negative_cross = (selected[:, 2] + selected[:, 3]) / 2.0
        positive_along = (selected[:, 0] + selected[:, 3]) / 2.0
        negative_along = (selected[:, 1] + selected[:, 2]) / 2.0
        swath[indices] = _central_distance_batch(positive_cross, negative_cross)
        along[indices] = _central_distance_batch(positive_along, negative_along)
    else:
        half = selected.shape[1] // 2
        diameters = _central_distance_batch(selected[:, :half], selected[:, half:])
        swath[indices] = np.max(diameters, axis=1)
        along[indices] = swath[indices]

    first = unit[:, 0, None, :]
    middle = unit[:, 1:-1, :]
    following = unit[:, 2:, :]
    numerator = np.abs(np.sum(first * np.cross(middle, following), axis=-1))
    denominator = (
        1.0
        + np.sum(first * middle, axis=-1)
        + np.sum(middle * following, axis=-1)
        + np.sum(following * first, axis=-1)
    )
    steradians = np.sum(2.0 * np.arctan2(numerator, denominator), axis=1)
    area[indices] = steradians * (WGS84_A / 1000.0) ** 2
    return swath, along, area


@lru_cache(maxsize=64)
def _sensor_kernel_inputs(
    sensor: SensorDefinition,
) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Cache immutable mounting and local-ray invariants by sensor definition."""
    boresight, boundary = sensor.generate_sensor_rays()
    rays = np.vstack((boresight, boundary))
    mounting = np.asarray(sensor.r_sensor_to_body, dtype=np.float64)
    mounting.setflags(write=False)
    rays.setflags(write=False)
    return mounting, rays


def project_footprint(
    time_s: float,
    sat_ecef_m: NDArray[np.float64],
    r_vvlh_to_ecef: NDArray[np.float64],
    body_to_vvlh: NDArray[np.float64],
    sensor: SensorDefinition,
) -> InstantaneousFootprint:
    """Project one footprint using Sensor -> Body -> VVLH -> ECEF active matrices."""
    sensor_to_body = sensor.r_sensor_to_body
    sensor_to_ecef = r_vvlh_to_ecef @ body_to_vvlh @ sensor_to_body
    origin = np.asarray(sat_ecef_m, dtype=float) + r_vvlh_to_ecef @ body_to_vvlh @ np.asarray(
        sensor.mount_offset_m
    )
    boresight, boundary_sensor = sensor.generate_sensor_rays()
    boresight_ecef = sensor_to_ecef @ boresight
    empty3 = np.empty((0, 3))
    empty2 = np.empty((0, 2))
    if not sensor.enabled:
        return InstantaneousFootprint(
            time_s, FootprintStatus.DISABLED, origin, boresight_ecef, None, empty3, empty2, 0
        )
    center = intersect_ray_wgs84(origin, boresight_ecef, -sat_ecef_m)
    hits = [
        intersect_ray_wgs84(origin, sensor_to_ecef @ ray, -sat_ecef_m) for ray in boundary_sensor
    ]
    valid_count = sum(hit is not None for hit in hits)
    if center is None:
        return InstantaneousFootprint(
            time_s,
            FootprintStatus.NO_INTERSECTION,
            origin,
            boresight_ecef,
            None,
            empty3,
            empty2,
            valid_count,
        )
    if valid_count != len(hits):
        return InstantaneousFootprint(
            time_s,
            FootprintStatus.PARTIAL,
            origin,
            boresight_ecef,
            center,
            empty3,
            empty2,
            valid_count,
        )
    vertices = np.vstack([hit.intercept_ecef for hit in hits])
    lat_lon = np.array([[hit.lat_deg, hit.lon_deg] for hit in hits])
    swath, along, area = _metrics(sensor, vertices)
    return InstantaneousFootprint(
        time_s,
        FootprintStatus.VALID,
        origin,
        boresight_ecef,
        center,
        vertices,
        lat_lon,
        valid_count,
        swath,
        along,
        area,
    )


def body_to_vvlh_from_attitude_solution(
    attitude: AttitudeSolution, orbit: OrbitStateSeries
) -> NDArray[np.float64]:
    """Convert existing STK reference-to-body quaternions to active Body-to-VVLH."""
    if attitude.time_s.shape != orbit.time_s.shape or not np.allclose(
        attitude.time_s, orbit.time_s, atol=1e-12, rtol=0
    ):
        raise ValueError("Attitude and orbit must share exactly one mission timebase")
    return Rotation.from_quat(attitude.quaternion_stk).inv().as_matrix()


def _project_sensor_series_scalar(
    orbit: OrbitStateSeries,
    sensor: SensorDefinition,
    body_to_vvlh: NDArray[np.float64],
) -> MissionGeometrySolution:
    """Reference implementation retained for vector/scalar scientific comparisons."""
    attitudes = np.asarray(body_to_vvlh, dtype=float)
    n = len(orbit.time_s)
    if attitudes.shape != (n, 3, 3):
        raise ValueError("Body-to-VVLH attitude must have shape (N, 3, 3)")
    footprints = tuple(
        project_footprint(
            orbit.time_s[index],
            orbit.r_ecef_m[index],
            orbit.r_ecef_to_vvlh[index].T,
            attitudes[index],
            sensor,
        )
        for index in range(n)
    )
    valid = np.array([footprint.center is not None for footprint in footprints])
    centers = np.full((n, 3), np.nan)
    for index in np.flatnonzero(valid):
        centers[index] = footprints[index].center.intercept_ecef
    velocity, speed, along, cross = ground_motion_from_centers(
        orbit.time_s, centers, valid, np.swapaxes(orbit.r_ecef_to_vvlh, 1, 2)
    )
    events = []
    for footprint in footprints:
        if footprint.status == FootprintStatus.PARTIAL:
            events.append(
                GeometryEvent(
                    footprint.time_s,
                    "PARTIAL_FOOTPRINT",
                    "One or more defining sensor rays miss WGS84; no polygon was created",
                )
            )
        elif footprint.status == FootprintStatus.NO_INTERSECTION:
            events.append(
                GeometryEvent(
                    footprint.time_s,
                    "BORESIGHT_OFF_EARTH",
                    "Sensor boresight does not intersect WGS84",
                    GeometrySeverity.ERROR,
                )
            )
    return MissionGeometrySolution(
        orbit, attitudes, footprints, centers, velocity, speed, along, cross, valid, tuple(events)
    )


def project_sensor_series(
    orbit: OrbitStateSeries,
    sensor: SensorDefinition,
    body_to_vvlh: NDArray[np.float64],
) -> MissionGeometrySolution:
    """Project a complete sensor series through batched Sensor-to-ECEF geometry."""
    attitudes = np.asarray(body_to_vvlh, dtype=float)
    n = len(orbit.time_s)
    if attitudes.shape != (n, 3, 3):
        raise ValueError("Body-to-VVLH attitude must have shape (N, 3, 3)")

    sensor_to_body, sensor_rays = _sensor_kernel_inputs(sensor)
    r_vvlh_to_ecef = np.swapaxes(orbit.r_ecef_to_vvlh, 1, 2)
    body_to_ecef = np.matmul(r_vvlh_to_ecef, attitudes)
    sensor_to_ecef = np.matmul(body_to_ecef, sensor_to_body)
    origins = orbit.r_ecef_m + np.einsum(
        "nij,j->ni", body_to_ecef, np.asarray(sensor.mount_offset_m, dtype=float), optimize=True
    )
    rays_ecef = np.einsum("nij,rj->nri", sensor_to_ecef, sensor_rays, optimize=True)
    empty3 = np.empty((0, 3))
    empty2 = np.empty((0, 2))

    if not sensor.enabled:
        footprints = tuple(
            InstantaneousFootprint(
                orbit.time_s[index],
                FootprintStatus.DISABLED,
                origins[index],
                rays_ecef[index, 0],
                None,
                empty3,
                empty2,
                0,
            )
            for index in range(n)
        )
        valid = np.zeros(n, dtype=bool)
        centers = np.full((n, 3), np.nan)
        velocity, speed, along, cross = ground_motion_from_centers(
            orbit.time_s, centers, valid, r_vvlh_to_ecef
        )
        return MissionGeometrySolution(
            orbit, attitudes, footprints, centers, velocity, speed, along, cross, valid
        )

    hits = intersect_rays_wgs84(
        origins[:, None, :], rays_ecef, -orbit.r_ecef_m[:, None, :]
    )
    center_valid = hits.valid[:, 0]
    boundary_valid = hits.valid[:, 1:]
    valid_boundary_count = np.sum(boundary_valid, axis=1)
    polygon_valid = center_valid & np.all(boundary_valid, axis=1)
    centers = hits.intercept_ecef[:, 0].copy()
    swath, along_length, area = _batch_metrics(
        sensor, hits.intercept_ecef[:, 1:], polygon_valid
    )

    footprints = []
    events = []
    boundary_count = sensor_rays.shape[0] - 1
    for index in range(n):
        center = None
        if center_valid[index]:
            center = GroundIntersection(
                hits.intercept_ecef[index, 0],
                float(hits.lat_deg[index, 0]),
                float(hits.lon_deg[index, 0]),
                float(hits.slant_range_km[index, 0]),
                float(hits.off_nadir_deg[index, 0]),
                float(hits.incidence_deg[index, 0]),
                float(hits.elevation_deg[index, 0]),
            )
        if not center_valid[index]:
            status = FootprintStatus.NO_INTERSECTION
        elif valid_boundary_count[index] != boundary_count:
            status = FootprintStatus.PARTIAL
        else:
            status = FootprintStatus.VALID
        if status == FootprintStatus.VALID:
            boundary_ecef = hits.intercept_ecef[index, 1:]
            boundary_lat_lon = np.column_stack(
                (hits.lat_deg[index, 1:], hits.lon_deg[index, 1:])
            )
        else:
            boundary_ecef = empty3
            boundary_lat_lon = empty2
        footprint = InstantaneousFootprint(
            float(orbit.time_s[index]),
            status,
            origins[index],
            rays_ecef[index, 0],
            center,
            boundary_ecef,
            boundary_lat_lon,
            int(valid_boundary_count[index]),
            float(swath[index]),
            float(along_length[index]),
            float(area[index]),
        )
        footprints.append(footprint)
        if status == FootprintStatus.PARTIAL:
            events.append(
                GeometryEvent(
                    footprint.time_s,
                    "PARTIAL_FOOTPRINT",
                    "One or more defining sensor rays miss WGS84; no polygon was created",
                )
            )
        elif status == FootprintStatus.NO_INTERSECTION:
            events.append(
                GeometryEvent(
                    footprint.time_s,
                    "BORESIGHT_OFF_EARTH",
                    "Sensor boresight does not intersect WGS84",
                    GeometrySeverity.ERROR,
                )
            )

    valid = center_valid
    velocity, speed, along, cross = ground_motion_from_centers(
        orbit.time_s, centers, valid, r_vvlh_to_ecef
    )
    return MissionGeometrySolution(
        orbit,
        attitudes,
        tuple(footprints),
        centers,
        velocity,
        speed,
        along,
        cross,
        valid,
        tuple(events),
    )
