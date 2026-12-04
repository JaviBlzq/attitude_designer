"""Deterministic feed-forward mission analysis over the validated domain engines."""

from __future__ import annotations

import hashlib
import json

import numpy as np
from scipy.spatial.transform import Rotation

from ..adcs.analysis import analyze_adcs, mission_adcs_context
from ..adcs.config import AnalysisFidelity
from ..adcs.feasibility import analyze_project_fmc
from ..domain.fmc import FMCConfig, FMCMode
from ..domain.mission import (
    MissionAttitudeSolution,
    MissionComputationStatus,
    MissionEvent,
    MissionEventDomain,
    MissionEventSeverity,
    MissionRequestContext,
    MissionSolution,
)
from ..domain.orbit import OrbitType
from ..domain.project import Project
from ..domain.solution import Severity
from ..engine.timeline import generate_solution
from ..orbit import KeplerianPropagator, SGP4Propagator
from ..orbit.j2_propagator import J2Propagator
from ..orbit.sgp4_propagator import SGP4PropagationError, TLEValidationError
from ..pointing import FMCLaw, ProgrammedAttitudeLaw


class MissionAnalysisSolution(MissionSolution):
    @property
    def closed_loop(self):
        return self.adcs.closed_loop if self.adcs else None

    @property
    def power_soc(self):
        return self.adcs.power_soc if self.adcs else None

    @property
    def keepout(self):
        return self.adcs.keepout if self.adcs else None

    @property
    def environment_series(self):
        return self.adcs.environment_series if self.adcs else ()


def _configuration_digest(data: dict[str, object]) -> str:
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _severity(value) -> MissionEventSeverity:
    if value == Severity.ERROR or getattr(value, "value", value) == "ERROR":
        return MissionEventSeverity.ERROR
    if value == Severity.WARNING or getattr(value, "value", value) == "WARNING":
        return MissionEventSeverity.WARNING
    return MissionEventSeverity.INFO


def _sample_index(time_s, event_time) -> int | None:
    if event_time is None or len(time_s) == 0:
        return None
    matches = np.flatnonzero(np.isclose(time_s, event_time, atol=1e-10, rtol=0))
    return int(matches[0]) if len(matches) else None


class MissionPipeline:
    """One-use orchestrator; every stage is evaluated at most once per request."""

    def __init__(
        self, project: Project, request_context: MissionRequestContext | None = None
    ) -> None:
        raw_project = project.to_dict()
        self.project = Project.from_dict(raw_project)
        canonical_project = self.project.to_dict()
        self.context = request_context or MissionRequestContext()
        self.digest = _configuration_digest(canonical_project)
        self.revision_id = str(self.context.revision_id or self.digest)
        self.request_id = (
            None if self.context.solve_request_id is None else str(self.context.solve_request_id)
        )
        self.programmed = None
        self.orbit = None
        self.final_attitude = None
        self.fmc = None
        self.feasibility = None
        self.legacy_adcs = None
        self.events: list[MissionEvent] = []

    def solve(self) -> MissionSolution:
        """Run Program -> Orbit -> nominal geometry -> FMC -> final geometry -> ADCS."""
        fmc_config = self._effective_fmc_config()
        boundaries = (
            self._fmc_boundaries(fmc_config) if self.project.mission_geometry.enabled else []
        )
        try:
            self.programmed = generate_solution(self.project, boundaries)
        except (TypeError, ValueError) as exc:
            return self._error("INVALID_ATTITUDE_PROGRAM", str(exc), MissionEventDomain.ATTITUDE)
        self._collect_attitude_events()
        if not self.project.mission_geometry.enabled:
            if self.project.adcs.fidelity != AnalysisFidelity.KINEMATICS_ONLY:
                try:
                    self.legacy_adcs = analyze_adcs(
                        self.programmed,
                        self.project.adcs,
                        self.project.config.boresight_axis,
                    )
                except (ValueError, np.linalg.LinAlgError) as exc:
                    return self._error("ADCS_SOLVE_FAILED", str(exc), MissionEventDomain.ADCS)
            self.events.append(
                MissionEvent(
                    MissionEventDomain.PIPELINE,
                    MissionEventSeverity.INFO,
                    "MISSION_GEOMETRY_DISABLED",
                    "Mission Geometry is disabled; the legacy attitude solution remains authoritative",
                )
            )
            return self._build_solution(MissionComputationStatus.DISABLED)
        if self.project.orbit is None:
            return self._error(
                "ORBIT_REQUIRED",
                "Mission Geometry is enabled but no orbit is configured",
                MissionEventDomain.ORBIT,
            )
        if self.project.sensor is None:
            return self._error(
                "SENSOR_REQUIRED",
                "Mission Geometry is enabled but no sensor is configured",
                MissionEventDomain.GEOMETRY,
            )
        if fmc_config.end_time_s > self.programmed.time_s[-1] + 1e-12:
            return self._error(
                "FMC_WINDOW_OUTSIDE_MISSION",
                "The FMC window extends beyond the canonical mission timebase",
                MissionEventDomain.FMC,
            )
        try:
            propagator = self._orbit_propagator()
            self.orbit = propagator.propagate(self.programmed.time_s, self.project.orbit.epoch_utc)
        except (TLEValidationError, SGP4PropagationError, ValueError, RuntimeError) as exc:
            return self._error("ORBIT_SOLVE_FAILED", str(exc), MissionEventDomain.ORBIT)
        programmed_matrices = ProgrammedAttitudeLaw(self.programmed).evaluate(self.orbit)
        try:
            self.fmc = FMCLaw(self.project.sensor, programmed_matrices, fmc_config).solve(
                self.orbit
            )
        except ValueError as exc:
            return self._error("FMC_SOLVE_FAILED", str(exc), MissionEventDomain.FMC)
        self.final_attitude = MissionAttitudeSolution(
            self.orbit.time_s,
            self.fmc.final_body_to_vvlh,
            # SciPy 1.13 (the Python 3.9 lock) requires a writable input buffer.
            Rotation.from_matrix(self.fmc.final_body_to_vvlh.copy()).as_quat(),
            self.fmc.body_rate_rad_s,
            self.fmc.body_accel_rad_s2,
        )
        self._collect_geometry_events()
        try:
            with mission_adcs_context(self.fmc.final_geometry, self.project.sensor):
                self.feasibility = analyze_project_fmc(self.project, self.fmc)
        except (ValueError, np.linalg.LinAlgError) as exc:
            return self._error("ADCS_SOLVE_FAILED", str(exc), MissionEventDomain.ADCS)
        self._collect_adcs_events()
        return self._build_solution(MissionComputationStatus.COMPLETE)

    def _effective_fmc_config(self) -> FMCConfig:
        if self.project.fmc is not None:
            return self.project.fmc
        duration = self.project.config.duration_s
        transition = min(3.0, duration / 2.0)
        return FMCConfig(
            enabled=False,
            mode=FMCMode.OFF,
            start_time_s=0.0,
            end_time_s=duration,
            transition_time_s=transition,
        )

    @staticmethod
    def _fmc_boundaries(config: FMCConfig) -> list[float]:
        if not config.enabled or config.mode == FMCMode.OFF or config.target_slowdown == 0:
            return []
        return [
            config.start_time_s,
            config.start_time_s + config.transition_time_s,
            config.end_time_s - config.transition_time_s,
            config.end_time_s,
        ]

    def _orbit_propagator(self):
        definition = self.project.orbit
        if definition.orbit_type == OrbitType.TLE:
            return SGP4Propagator(definition.tle)
        if definition.orbit_type in (OrbitType.J2_SECULAR, OrbitType.J2_NUMERICAL):
            mode = "secular" if definition.orbit_type == OrbitType.J2_SECULAR else "rk45"
            return J2Propagator(definition.keplerian, mode)
        if definition.orbit_type == OrbitType.KEPLERIAN:
            return KeplerianPropagator(definition.keplerian)
        raise ValueError(f"Unsupported orbit type: {definition.orbit_type}")

    def _collect_attitude_events(self) -> None:
        for event in self.programmed.events + self.programmed.constraint_violations:
            self.events.append(
                MissionEvent(
                    MissionEventDomain.ATTITUDE,
                    _severity(event.severity),
                    event.type.value,
                    event.message,
                    float(event.time_s),
                    _sample_index(self.programmed.time_s, event.time_s),
                )
            )
        for warning in self.programmed.warnings:
            self.events.append(
                MissionEvent(
                    MissionEventDomain.ATTITUDE,
                    MissionEventSeverity.WARNING,
                    "ATTITUDE_WARNING",
                    warning,
                )
            )

    def _collect_geometry_events(self) -> None:
        for event in self.fmc.events:
            self.events.append(
                MissionEvent(
                    MissionEventDomain.FMC,
                    _severity(event.severity),
                    event.code,
                    event.message,
                    float(event.time_s),
                    _sample_index(self.orbit.time_s, event.time_s),
                )
            )

    def _collect_adcs_events(self) -> None:
        for event in self.feasibility.adcs.events:
            domain = MissionEventDomain.ACTUATOR if event.wheel else MissionEventDomain.ADCS
            self.events.append(
                MissionEvent(
                    domain,
                    _severity(event.severity),
                    event.type.value,
                    event.message,
                    float(event.time_s),
                    _sample_index(self.orbit.time_s, event.time_s),
                )
            )

    def _error(self, code: str, message: str, domain: MissionEventDomain) -> MissionSolution:
        self.events.append(MissionEvent(domain, MissionEventSeverity.ERROR, code, message))
        return self._build_solution(MissionComputationStatus.PARTIAL_ERROR)

    def _build_solution(self, status: MissionComputationStatus) -> MissionSolution:
        self._freeze_programmed_arrays()
        feasibility = self.feasibility
        adcs = feasibility.adcs if feasibility is not None else self.legacy_adcs
        geometry = self.fmc.final_geometry if self.fmc is not None else None
        time = (
            self.programmed.time_s if self.programmed is not None else np.empty(0, dtype=np.float64)
        )
        warnings = tuple(
            event.message for event in self.events if event.severity == MissionEventSeverity.WARNING
        )
        errors = tuple(
            event.message for event in self.events if event.severity == MissionEventSeverity.ERROR
        )
        validation = []
        if self.programmed is not None:
            validation.append("programmed_attitude_shapes")
        if status == MissionComputationStatus.COMPLETE:
            validation.extend(
                ("canonical_timebase", "domain_shape_invariants", "geometry_validity_mask")
            )
        return MissionAnalysisSolution(
            self.revision_id,
            self.request_id,
            self.digest,
            self.project.mission_geometry.enabled,
            status,
            time,
            self.programmed,
            self.orbit,
            self.final_attitude,
            geometry,
            self.fmc,
            adcs,
            feasibility,
            feasibility.geometry_status if feasibility is not None else None,
            feasibility.adcs_status if feasibility is not None else None,
            feasibility.combined_status if feasibility is not None else None,
            tuple(self.events),
            warnings,
            errors,
            tuple(validation),
            self._summary(),
        )

    def _freeze_programmed_arrays(self) -> None:
        if self.programmed is None:
            return
        for name in (
            "time_s",
            "roll_deg",
            "pitch_deg",
            "yaw_deg",
            "quaternion_stk",
            "ypr_rate_deg_s",
            "ypr_accel_deg_s2",
            "body_rate_deg_s",
            "body_accel_deg_s2",
            "body_jerk_deg_s3",
        ):
            getattr(self.programmed, name).setflags(write=False)

    def _summary(self) -> dict[str, object]:
        summary: dict[str, object] = {
            "mission_geometry_enabled": self.project.mission_geometry.enabled,
            "s_max": None,
        }
        if self.programmed is not None:
            summary["duration_s"] = float(self.programmed.time_s[-1] - self.programmed.time_s[0])
            summary["sample_count"] = len(self.programmed.time_s)
        if self.orbit is not None:
            summary["altitude_min_m"] = float(np.min(self.orbit.alt_m))
            summary["altitude_max_m"] = float(np.max(self.orbit.alt_m))
        if self.fmc is not None:
            summary["fmc_mode"] = self.fmc.config.mode.value
            summary["valid_footprint_percent"] = float(
                100.0 * np.mean(self.fmc.final_geometry.valid_center)
            )
            valid_footprints = [
                footprint
                for footprint in self.fmc.final_geometry.footprints
                if np.isfinite(footprint.swath_width_km)
            ]
            if valid_footprints:
                summary["swath_width_km"] = float(
                    np.median([item.swath_width_km for item in valid_footprints])
                )
                summary["along_track_length_km"] = float(
                    np.median([item.along_track_length_km for item in valid_footprints])
                )
        if self.feasibility is not None:
            result = self.feasibility
            summary.update(
                {
                    "requested_s": result.requested_s,
                    "achieved_s": result.achieved_s,
                    "nominal_ground_speed_m_s": result.nominal_ground_speed_m_s,
                    "desired_ground_speed_m_s": result.desired_ground_speed_m_s,
                    "achieved_ground_speed_m_s": result.achieved_ground_speed_m_s,
                    "residual_ground_speed_m_s": result.residual_ground_speed_m_s,
                    "nominal_along_speed_m_s": result.nominal_along_speed_m_s,
                    "achieved_along_speed_m_s": result.achieved_along_speed_m_s,
                    "peak_body_rate_rad_s": result.peak_body_rate_rad_s,
                    "peak_body_accel_rad_s2": result.peak_body_accel_rad_s2,
                    "peak_body_torque_Nm": result.peak_body_torque_Nm,
                    "worst_rw_torque_usage": result.worst_torque_usage,
                    "worst_rw_momentum_usage": result.worst_momentum_usage,
                    "worst_rw_rpm_usage": result.worst_rpm_usage,
                    "limiting_constraint": result.limiting_constraint,
                }
            )
        return summary


def solve_mission(
    project: Project, request_context: MissionRequestContext | None = None
) -> MissionSolution:
    """Pure non-GUI entry point for one requested mission analysis."""
    return MissionPipeline(project, request_context).solve()
