"""Top-level immutable mission result and cross-domain invariants."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray

from .fmc import FMCResult, GeometryFeasibility
from .mission_solution import MissionGeometrySolution
from .orbit import OrbitStateSeries
from .solution import AttitudeSolution

if TYPE_CHECKING:
    from ..adcs.feasibility import FMCFeasibilityResult
    from ..adcs.solution import AdcsSolution


class MissionInvariantError(RuntimeError):
    """An internal producer violated the unified mission data contract."""


class MissionComputationStatus(str, Enum):
    COMPLETE = "COMPLETE"
    DISABLED = "DISABLED"
    PARTIAL_ERROR = "PARTIAL_ERROR"


class MissionEventDomain(str, Enum):
    ORBIT = "ORBIT"
    GEOMETRY = "GEOMETRY"
    ATTITUDE = "ATTITUDE"
    FMC = "FMC"
    ADCS = "ADCS"
    ACTUATOR = "ACTUATOR"
    PIPELINE = "PIPELINE"


class MissionEventSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


@dataclass(frozen=True)
class MissionEvent:
    domain: MissionEventDomain
    severity: MissionEventSeverity
    code: str
    message: str
    time_s: Optional[float] = None
    sample_index: Optional[int] = None


@dataclass(frozen=True)
class MissionRequestContext:
    """Plain identifiers used by callers to reject stale asynchronous results."""

    revision_id: Optional[str] = None
    solve_request_id: Optional[str] = None


def _readonly_view(value, shape, name):
    array = np.asarray(value)
    if array.shape != shape or not np.all(np.isfinite(array)):
        raise MissionInvariantError(f"{name} must be finite with shape {shape}")
    view = array.view()
    view.setflags(write=False)
    return view


@dataclass(frozen=True)
class MissionAttitudeSolution:
    """Final physical attitude and inertial body kinematics on mission time."""

    time_s: NDArray[np.float64]
    body_to_vvlh: NDArray[np.float64]
    quaternion_xyzw: NDArray[np.float64]
    body_rate_rad_s: NDArray[np.float64]
    body_accel_rad_s2: NDArray[np.float64]

    def __post_init__(self) -> None:
        n = len(self.time_s)
        for name, shape in (
            ("time_s", (n,)),
            ("body_to_vvlh", (n, 3, 3)),
            ("quaternion_xyzw", (n, 4)),
            ("body_rate_rad_s", (n, 3)),
            ("body_accel_rad_s2", (n, 3)),
        ):
            object.__setattr__(self, name, _readonly_view(getattr(self, name), shape, name))
        if n < 2 or not np.all(np.diff(self.time_s) > 0):
            raise MissionInvariantError("Final attitude time must be strictly increasing")
        if not np.allclose(
            self.body_to_vvlh @ np.swapaxes(self.body_to_vvlh, 1, 2),
            np.eye(3),
            atol=1e-12,
            rtol=0,
        ):
            raise MissionInvariantError("Final attitude matrices must lie in SO(3)")
        if not np.allclose(
            np.linalg.norm(self.quaternion_xyzw, axis=1), 1.0, atol=1e-10, rtol=0
        ):
            raise MissionInvariantError("Final attitude quaternions must have unit norm")


@dataclass(frozen=True)
class MissionSolution:
    """Published output of one deterministic, revision-tagged mission solve."""

    revision_id: str
    solve_request_id: Optional[str]
    configuration_digest: str
    mission_geometry_enabled: bool
    computation_status: MissionComputationStatus
    time_s: NDArray[np.float64]
    programmed_attitude: Optional[AttitudeSolution] = None
    orbit: Optional[OrbitStateSeries] = None
    final_attitude: Optional[MissionAttitudeSolution] = None
    mission_geometry: Optional[MissionGeometrySolution] = None
    fmc: Optional[FMCResult] = None
    adcs: Optional[AdcsSolution] = None
    fmc_feasibility: Optional[FMCFeasibilityResult] = None
    geometry_status: Optional[GeometryFeasibility] = None
    adcs_status: Optional[GeometryFeasibility] = None
    fmc_status: Optional[GeometryFeasibility] = None
    events: tuple[MissionEvent, ...] = ()
    warnings: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    validation: tuple[str, ...] = ()
    summary_metrics: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        time = np.asarray(self.time_s, dtype=np.float64)
        if time.ndim != 1 or not np.all(np.isfinite(time)):
            raise MissionInvariantError("Mission time must be a finite 1D array")
        if len(time) > 1 and not np.all(np.diff(time) > 0):
            raise MissionInvariantError("Mission time must be strictly increasing")
        time_view = time.view()
        time_view.setflags(write=False)
        object.__setattr__(self, "time_s", time_view)
        if not self.revision_id or not self.configuration_digest:
            raise MissionInvariantError("Mission solutions require revision and configuration IDs")
        if self.programmed_attitude is not None:
            self.programmed_attitude.validate_arrays()
            self._same_time(self.programmed_attitude.time_s, "programmed attitude")
        if self.orbit is not None:
            self._same_time(self.orbit.time_s, "orbit")
        if self.final_attitude is not None:
            self._same_time(self.final_attitude.time_s, "final attitude")
        if self.mission_geometry is not None:
            if self.mission_geometry.orbit is not self.orbit:
                raise MissionInvariantError("Final geometry must reference the published orbit")
            valid = self.mission_geometry.valid_center
            centers = self.mission_geometry.footprint_center_ecef_m
            if np.any(~np.all(np.isfinite(centers[valid]), axis=1)):
                raise MissionInvariantError("Valid footprint centers must be finite")
            if np.any(~np.all(np.isnan(centers[~valid]), axis=1)):
                raise MissionInvariantError("Invalid footprint centers must use NaN, never zeros")
        if self.fmc is not None:
            if self.fmc.final_geometry is not self.mission_geometry:
                raise MissionInvariantError("FMC final geometry must be the published geometry")
            if self.fmc.nominal_geometry.orbit is not self.orbit:
                raise MissionInvariantError("FMC nominal geometry must reference the same orbit")
        if self.adcs is not None:
            self.adcs.validate_arrays()
            self._same_time(self.adcs.time_s, "ADCS")
        if self.fmc_feasibility is not None and (
            self.fmc_feasibility.fmc is not self.fmc or self.fmc_feasibility.adcs is not self.adcs
        ):
            raise MissionInvariantError("Feasibility must reference the published FMC and ADCS")
        if (
            self.mission_geometry_enabled
            and self.computation_status == MissionComputationStatus.COMPLETE
            and any(
                value is None
                for value in (
                    self.programmed_attitude,
                    self.orbit,
                    self.final_attitude,
                    self.mission_geometry,
                    self.fmc,
                    self.adcs,
                    self.fmc_feasibility,
                )
            )
        ):
            raise MissionInvariantError("A complete enabled mission is missing a domain result")

    def _same_time(self, candidate, domain: str) -> None:
        value = np.asarray(candidate, dtype=np.float64)
        if value.shape != self.time_s.shape or not np.array_equal(value, self.time_s):
            raise MissionInvariantError(f"{domain} does not use the canonical mission timebase")

    def belongs_to(self, revision_id: object, solve_request_id: object = None) -> bool:
        """Return whether this result may replace a caller's current revision."""
        revision_matches = self.revision_id == str(revision_id)
        request_matches = solve_request_id is None or self.solve_request_id == str(solve_request_id)
        return revision_matches and request_matches
