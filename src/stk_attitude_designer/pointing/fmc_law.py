"""Vector Forward Motion Compensation on the WGS84 footprint-center trajectory."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

from ..domain.fmc import FMCConfig, FMCMode, FMCResult, GeometryFeasibility
from ..domain.mission_solution import GeometryEvent, GeometrySeverity
from ..domain.orbit import OrbitStateSeries
from ..domain.sensor import SensorDefinition
from ..geometry.ground_track import ground_motion_from_centers
from ..geometry.sensor_footprint import FootprintStatus, project_sensor_series
from ..geometry.wgs84 import ecef_to_geodetic, geodetic_to_ecef, intersect_ray_wgs84
from .base import PointingLaw
from .composer import (
    compose_programmed_correction,
    inertial_body_kinematics,
    minimal_active_rotation,
)
from .programmed_law import validate_programmed_matrices


def quintic_blend(u):
    value = np.clip(np.asarray(u, dtype=float), 0.0, 1.0)
    return 10.0 * value**3 - 15.0 * value**4 + 6.0 * value**5


def effective_slowdown(time_s: NDArray[np.float64], config: FMCConfig) -> NDArray[np.float64]:
    time = np.asarray(time_s, dtype=float)
    result = np.zeros_like(time)
    target = config.target_slowdown
    if target == 0.0:
        return result
    entry = (time >= config.start_time_s) & (time < config.start_time_s + config.transition_time_s)
    hold = (time >= config.start_time_s + config.transition_time_s) & (
        time <= config.end_time_s - config.transition_time_s
    )
    exit_mask = (time > config.end_time_s - config.transition_time_s) & (time <= config.end_time_s)
    result[entry] = target * quintic_blend(
        (time[entry] - config.start_time_s) / config.transition_time_s
    )
    result[hold] = target
    result[exit_mask] = target * (
        1.0
        - quintic_blend(
            (time[exit_mask] - (config.end_time_s - config.transition_time_s))
            / config.transition_time_s
        )
    )
    return result


def _surface_point(candidate: NDArray[np.float64]) -> NDArray[np.float64]:
    latitude, longitude, _ = ecef_to_geodetic(candidate)
    return geodetic_to_ecef(latitude, longitude, 0.0)


def _geometry_feasibility(geometry, events) -> GeometryFeasibility:
    if any(
        footprint.status == FootprintStatus.NO_INTERSECTION for footprint in geometry.footprints
    ) or any(event.severity == GeometrySeverity.ERROR for event in events):
        return GeometryFeasibility.FAIL
    if any(footprint.status == FootprintStatus.PARTIAL for footprint in geometry.footprints) or any(
        event.severity == GeometrySeverity.WARNING for event in events
    ):
        return GeometryFeasibility.WARNING
    return GeometryFeasibility.PASS


def _window_indices(time: NDArray[np.float64], config: FMCConfig):
    boundaries = [
        config.start_time_s,
        config.start_time_s + config.transition_time_s,
        config.end_time_s - config.transition_time_s,
        config.end_time_s,
    ]
    indices = []
    for boundary in boundaries:
        matches = np.flatnonzero(np.isclose(time, boundary, atol=1e-10, rtol=0))
        if len(matches) != 1:
            raise ValueError(
                "FMC start, ramp and end boundaries must be present on the common mission timebase"
            )
        indices.append(int(matches[0]))
    return tuple(indices)


def _desired_slowdown_path(
    orbit: OrbitStateSeries,
    nominal,
    slowdown: NDArray[np.float64],
    indices,
) -> NDArray[np.float64]:
    time = orbit.time_s
    start, _, _, _ = indices
    desired = nominal.footprint_center_ecef_m.copy()
    integrated = desired.copy()
    r_vvlh_to_ecef = np.swapaxes(orbit.r_ecef_to_vvlh, 1, 2)
    for index in range(start + 1, len(time)):
        velocities = []
        for sample in (index - 1, index):
            along_axis = r_vvlh_to_ecef[sample, :, 0]
            normal = nominal.footprint_center_ecef_m[sample]
            normal = normal / np.linalg.norm(normal)
            tangent_along = along_axis - np.dot(along_axis, normal) * normal
            tangent_along /= np.linalg.norm(tangent_along)
            velocities.append(
                nominal.ground_velocity_ecef_m_s[sample]
                - slowdown[sample] * nominal.ground_velocity_along_m_s[sample] * tangent_along
            )
        dt = time[index] - time[index - 1]
        integrated[index] = _surface_point(
            integrated[index - 1] + 0.5 * dt * (velocities[0] + velocities[1])
        )
        desired[index] = integrated[index]
    return desired


def _desired_ground_lock_path(
    nominal, config: FMCConfig, slowdown: NDArray[np.float64], indices
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    time = nominal.orbit.time_s
    start, entry_end, exit_start, _ = indices
    desired = nominal.footprint_center_ecef_m.copy()
    lock_point = nominal.footprint_center_ecef_m[start].copy()
    for index in range(start, entry_end + 1):
        blend = quintic_blend((time[index] - time[start]) / config.transition_time_s)
        desired[index] = _surface_point(
            (1.0 - blend) * nominal.footprint_center_ecef_m[index] + blend * lock_point
        )
    desired[entry_end : exit_start + 1] = lock_point
    for index in range(exit_start + 1, len(time)):
        velocities = [
            (1.0 - slowdown[sample]) * nominal.ground_velocity_ecef_m_s[sample]
            for sample in (index - 1, index)
        ]
        dt = time[index] - time[index - 1]
        desired[index] = _surface_point(
            desired[index - 1] + 0.5 * dt * (velocities[0] + velocities[1])
        )
    return desired, lock_point


class FMCLaw(PointingLaw):
    def __init__(
        self,
        sensor: SensorDefinition,
        programmed_body_to_vvlh: NDArray[np.float64],
        config: FMCConfig,
    ):
        self.sensor = sensor
        self.programmed_body_to_vvlh = programmed_body_to_vvlh
        self.config = config
        self.last_result = None

    def evaluate(self, orbit: OrbitStateSeries) -> NDArray[np.float64]:
        self.last_result = self.solve(orbit)
        return self.last_result.final_body_to_vvlh

    def _failed_result(self, orbit, programmed, nominal, events):
        n = len(orbit.time_s)
        rate, accel = inertial_body_kinematics(orbit, programmed)
        nan3 = np.full((n, 3), np.nan)
        nan1 = np.full(n, np.nan)
        return FMCResult(
            self.config,
            GeometryFeasibility.FAIL,
            nominal,
            nominal,
            programmed,
            np.broadcast_to(np.eye(3), (n, 3, 3)),
            effective_slowdown(orbit.time_s, self.config),
            nan3,
            nan3,
            nominal.ground_speed_m_s,
            nan1,
            nominal.ground_speed_m_s,
            nan1,
            nominal.ground_velocity_along_m_s,
            nan1,
            nominal.ground_velocity_along_m_s,
            rate,
            accel,
            rate,
            accel,
            events=tuple(events),
        )

    def solve(self, orbit: OrbitStateSeries) -> FMCResult:
        programmed = validate_programmed_matrices(self.programmed_body_to_vvlh, orbit)
        nominal = project_sensor_series(orbit, self.sensor, programmed)
        n = len(orbit.time_s)
        identity = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
        nominal_rate, nominal_accel = inertial_body_kinematics(orbit, programmed)
        inactive = (
            not self.config.enabled
            or self.config.mode == FMCMode.OFF
            or self.config.target_slowdown == 0.0
        )
        if inactive:
            zeros = np.zeros(n)
            return FMCResult(
                self.config,
                _geometry_feasibility(nominal, nominal.events),
                nominal,
                nominal,
                programmed,
                identity,
                zeros,
                nominal.footprint_center_ecef_m,
                nominal.ground_velocity_ecef_m_s,
                nominal.ground_speed_m_s,
                nominal.ground_speed_m_s,
                nominal.ground_speed_m_s,
                np.zeros(n),
                nominal.ground_velocity_along_m_s,
                nominal.ground_velocity_along_m_s,
                nominal.ground_velocity_along_m_s,
                nominal_rate,
                nominal_accel,
                nominal_rate,
                nominal_accel,
                events=nominal.events,
            )
        if self.config.end_time_s > orbit.time_s[-1]:
            raise ValueError("FMC window extends beyond the mission timebase")
        indices = _window_indices(orbit.time_s, self.config)
        start, _, _, end = indices
        events = list(nominal.events)
        if not np.all(nominal.valid_center[start : end + 1]):
            events.append(
                GeometryEvent(
                    self.config.start_time_s,
                    "FMC_INITIALIZATION_INVALID",
                    "FMC requires a continuous valid nominal boresight footprint over its window",
                    GeometrySeverity.ERROR,
                )
            )
            return self._failed_result(orbit, programmed, nominal, events)
        if self.config.mode == FMCMode.GROUND_LOCK:
            cross_motion = nominal.ground_velocity_cross_m_s[start : end + 1]
            if np.nanmax(np.abs(cross_motion)) > 0.01:
                events.append(
                    GeometryEvent(
                        self.config.start_time_s,
                        "GROUND_LOCK_SUPPRESSES_FOOTPRINT_SCAN",
                        "Ground Lock fixes the center point and therefore suppresses programmed cross-track center motion",
                        GeometrySeverity.WARNING,
                    )
                )
        slowdown = effective_slowdown(orbit.time_s, self.config)
        lock_point = None
        if self.config.mode == FMCMode.GROUND_LOCK:
            desired, lock_point = _desired_ground_lock_path(nominal, self.config, slowdown, indices)
        else:
            desired = _desired_slowdown_path(orbit, nominal, slowdown, indices)
        desired_valid = np.all(np.isfinite(desired), axis=1)
        r_vvlh_to_ecef = np.swapaxes(orbit.r_ecef_to_vvlh, 1, 2)
        desired_velocity, desired_speed, desired_along, _ = ground_motion_from_centers(
            orbit.time_s, desired, desired_valid, r_vvlh_to_ecef
        )
        correction = identity.copy()
        final = programmed.copy()
        boresight_sensor, _ = self.sensor.generate_sensor_rays()
        boresight_body = self.sensor.r_sensor_to_body @ boresight_sensor
        failures = []
        for index in range(start, n):
            correction_i = np.eye(3)
            final_i = programmed[index]
            for _ in range(2):
                origin = orbit.r_ecef_m[index] + (
                    r_vvlh_to_ecef[index]
                    @ final_i
                    @ np.asarray(self.sensor.mount_offset_m, dtype=float)
                )
                los_ecef = desired[index] - origin
                norm = np.linalg.norm(los_ecef)
                if norm <= 1e-6:
                    failures.append((index, "FMC_SINGULAR_LOS", "Desired LOS has zero range"))
                    break
                desired_vvlh = orbit.r_ecef_to_vvlh[index] @ (los_ecef / norm)
                desired_in_programmed_body = programmed[index].T @ desired_vvlh
                correction_i = minimal_active_rotation(boresight_body, desired_in_programmed_body)
                final_i = compose_programmed_correction(programmed[index], correction_i)
            else:
                origin = orbit.r_ecef_m[index] + (
                    r_vvlh_to_ecef[index]
                    @ final_i
                    @ np.asarray(self.sensor.mount_offset_m, dtype=float)
                )
                ray_ecef = r_vvlh_to_ecef[index] @ final_i @ boresight_body
                hit = intersect_ray_wgs84(origin, ray_ecef, -orbit.r_ecef_m[index])
                miss = (
                    np.inf if hit is None else np.linalg.norm(hit.intercept_ecef - desired[index])
                )
                if miss > self.config.point_tolerance_m:
                    failures.append(
                        (
                            index,
                            "FMC_TARGET_NOT_VISIBLE",
                            f"Desired ground point is not the first WGS84 intersection (error {miss:.6g} m)",
                        )
                    )
                off_nadir = np.rad2deg(
                    np.arctan2(
                        np.linalg.norm(np.cross(ray_ecef, -orbit.r_ecef_m[index])),
                        np.dot(ray_ecef, -orbit.r_ecef_m[index]),
                    )
                )
                if off_nadir > self.config.max_off_nadir_deg:
                    failures.append(
                        (
                            index,
                            "FMC_OFF_NADIR_LIMIT",
                            f"FMC off-nadir {off_nadir:.6g} deg exceeds limit",
                        )
                    )
            correction[index] = correction_i
            final[index] = final_i
        for index, code, message in failures:
            events.append(
                GeometryEvent(float(orbit.time_s[index]), code, message, GeometrySeverity.ERROR)
            )
        final_geometry = project_sensor_series(orbit, self.sensor, final)
        events.extend(final_geometry.events)
        final_rate, final_accel = inertial_body_kinematics(orbit, final)
        residual_velocity = final_geometry.ground_velocity_ecef_m_s - desired_velocity
        residual_speed = np.linalg.norm(residual_velocity, axis=1)
        feasibility = _geometry_feasibility(final_geometry, events)
        return FMCResult(
            self.config,
            feasibility,
            nominal,
            final_geometry,
            final,
            correction,
            slowdown,
            desired,
            desired_velocity,
            nominal.ground_speed_m_s,
            desired_speed,
            final_geometry.ground_speed_m_s,
            residual_speed,
            nominal.ground_velocity_along_m_s,
            desired_along,
            final_geometry.ground_velocity_along_m_s,
            nominal_rate,
            nominal_accel,
            final_rate,
            final_accel,
            lock_point,
            tuple(events),
        )
