"""Mission/FMC adapter and feasibility policy over the canonical v3 ADCS engine."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

import numpy as np

from ..domain.fmc import FMCMode, FMCResult, GeometryFeasibility
from ..domain.limits import AttitudeLimits
from ..domain.mission_solution import GeometrySeverity
from ..engine.kinematics import derivative
from .allocation import wheel_configuration_metrics
from .analysis import analyze_adcs
from .config import AdcsConfig
from .kinematics_input import AdcsKinematics
from .solution import AdcsSolution

FeasibilityStatus = GeometryFeasibility


@dataclass(frozen=True)
class FMCFeasibilityResult:
    """UI-ready diagnostics; AdcsSolution alone owns the wheel timelines."""

    fmc: FMCResult
    adcs: AdcsSolution
    geometry_status: FeasibilityStatus
    adcs_status: FeasibilityStatus
    combined_status: FeasibilityStatus
    requested_s: float
    achieved_s: Optional[float]
    nominal_ground_speed_m_s: Optional[float]
    desired_ground_speed_m_s: Optional[float]
    achieved_ground_speed_m_s: Optional[float]
    residual_ground_speed_m_s: Optional[float]
    nominal_along_speed_m_s: Optional[float]
    achieved_along_speed_m_s: Optional[float]
    peak_body_rate_rad_s: float
    peak_body_accel_rad_s2: float
    peak_body_torque_Nm: float
    worst_torque_usage: float
    worst_momentum_usage: float
    worst_rpm_usage: float
    limiting_constraint: dict[str, object]
    wheel_configuration: dict[str, object]
    constraint_checks: tuple[dict[str, object], ...]
    warnings: tuple[str, ...]


def _status(usage: float, warning_margin: float) -> FeasibilityStatus:
    if usage > 1.0 + 1e-12:
        return FeasibilityStatus.FAIL
    if usage >= 1.0 - warning_margin - 1e-12:
        return FeasibilityStatus.WARNING
    return FeasibilityStatus.PASS


def _worst(*statuses):
    order = {FeasibilityStatus.PASS: 0, FeasibilityStatus.WARNING: 1, FeasibilityStatus.FAIL: 2}
    return max(statuses, key=order.__getitem__)


def analyze_fmc_feasibility(
    fmc: FMCResult, config: AdcsConfig, limits: Optional[AttitudeLimits] = None
) -> FMCFeasibilityResult:
    """Analyze the exact Phase 4 law without changing its trajectory or wheel state.

    All actuator constraints apply over the entire mission, including initial RPM
    and post-window motion. Ground summaries use the settled dwell interior to
    avoid the two-sample derivative stencil crossing acquisition/release ramps.
    """
    geometry = fmc.final_geometry
    orbit = geometry.orbit
    time = orbit.time_s
    rays = np.array([p.boresight_ray_ecef for p in geometry.footprints])
    nadir = -orbit.r_ecef_m / np.linalg.norm(orbit.r_ecef_m, axis=1)[:, None]
    off_nadir = np.rad2deg(np.arccos(np.clip(np.einsum("ij,ij->i", rays, nadir), -1, 1)))
    kinematics = AdcsKinematics(time, fmc.body_rate_rad_s, fmc.body_accel_rad_s2, off_nadir)
    # v3's non-strict option is a presentation policy. Physical mission saturation
    # is always an error; do not mutate the project while selecting that policy.
    adcs = analyze_adcs(kinematics, replace(config, strict_actuator_limits=True))
    metrics = adcs.summary_metrics
    wheels = wheel_configuration_metrics(config.wheels)
    checks = [dict(metrics["limiting_constraint"])]
    if limits is not None:
        for field, label, values in (
            ("max_body_rate_deg_s", "Body Rate", kinematics.body_rate_deg_s),
            ("max_body_accel_deg_s2", "Body Acceleration", kinematics.body_accel_deg_s2),
            ("max_body_jerk_deg_s3", "Body Jerk", derivative(kinematics.body_accel_deg_s2, time)),
        ):
            setting = getattr(limits, field)
            if not setting.enabled:
                continue
            if not np.isfinite(setting.value) or setting.value <= 0:
                raise ValueError(f"{label} limit must be finite and positive")
            norms = np.linalg.norm(values, axis=1)
            index = int(np.argmax(norms))
            usage = float(norms[index] / setting.value)
            checks.append(
                {
                    "name": label,
                    "category": label,
                    "wheel": "",
                    "peak_value": float(norms[index]),
                    "limit": setting.value,
                    "usage": usage,
                    "margin_fraction": 1 - usage,
                    "time_s": float(time[index]),
                }
            )
    limiting = max(checks, key=lambda item: float(item.get("usage", 0.0)))
    status = _status(float(limiting.get("usage", 0.0)), config.warning_margin_fraction)
    if wheels["condition_number"] > 100:
        status = _worst(status, FeasibilityStatus.WARNING)
    if not wheels["controllable"]:
        status = FeasibilityStatus.FAIL
        limiting = {
            "name": "CONTROLLABILITY_LOSS",
            "category": "Controllability",
            "peak_value": wheels["rank"],
            "limit": 3,
            "time_s": float(time[0]),
            "usage": float("inf"),
            "margin_fraction": float("-inf"),
        }
    geometry_status = fmc.geometry_feasibility
    if geometry_status == FeasibilityStatus.FAIL:
        failure = next((e for e in fmc.events if e.severity == GeometrySeverity.ERROR), None)
        limiting = {
            "name": failure.code if failure else "INVALID_GEOMETRY",
            "category": "Geometry",
            "time_s": failure.time_s if failure else float(time[0]),
        }
    settled = (time > fmc.config.start_time_s + fmc.config.transition_time_s) & (
        time < fmc.config.end_time_s - fmc.config.transition_time_s
    )
    if fmc.config.mode == FMCMode.OFF or not fmc.config.enabled:
        settled = np.ones(len(time), dtype=bool)
    # Require the differentiation stencil to remain strictly inside the dwell.
    settled &= np.r_[False, settled[:-1]] & np.r_[settled[1:], False]

    def median(values):
        selected = np.asarray(values)[settled]
        selected = selected[np.isfinite(selected)]
        return float(np.median(selected)) if len(selected) else None

    valid_ratio = np.abs(fmc.nominal_along_speed_m_s) > 1e-6
    ratio = np.full(len(time), np.nan)
    ratio[valid_ratio] = (
        fmc.achieved_along_speed_m_s[valid_ratio] / fmc.nominal_along_speed_m_s[valid_ratio]
    )
    achieved_ratio = median(ratio)
    residual = fmc.residual_ground_speed_m_s[settled]
    residual = residual[np.isfinite(residual)]
    warnings = list(adcs.warnings) + [
        e.message for e in fmc.events if e.severity != GeometrySeverity.INFO
    ]
    if not np.any(settled):
        warnings.append("No settled interior samples available for ground-speed summary")
    return FMCFeasibilityResult(
        fmc,
        adcs,
        geometry_status,
        status,
        _worst(geometry_status, status),
        fmc.config.target_slowdown,
        None if achieved_ratio is None else 1 - achieved_ratio,
        median(fmc.nominal_ground_speed_m_s),
        median(fmc.desired_ground_speed_m_s),
        median(fmc.achieved_ground_speed_m_s),
        float(np.max(residual)) if len(residual) else None,
        median(fmc.nominal_along_speed_m_s),
        median(fmc.achieved_along_speed_m_s),
        float(np.max(np.linalg.norm(fmc.body_rate_rad_s, axis=1))),
        float(np.max(np.linalg.norm(fmc.body_accel_rad_s2, axis=1))),
        float(metrics["peak_body_torque_Nm"]),
        1 - float(metrics["minimum_torque_margin_fraction"]),
        1 - float(metrics["minimum_momentum_margin_fraction"]),
        1 - float(metrics["minimum_speed_margin_fraction"]),
        limiting,
        wheels,
        tuple(checks),
        tuple(warnings),
    )


def analyze_project_fmc(project, fmc: FMCResult) -> FMCFeasibilityResult:
    """Always use current project hardware and body limits; no cached feasibility."""
    return analyze_fmc_feasibility(fmc, project.adcs, project.limits)
