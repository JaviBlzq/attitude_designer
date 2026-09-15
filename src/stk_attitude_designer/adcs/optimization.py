"""Lightweight bounded-search maneuver optimization."""

from __future__ import annotations

import logging
import typing
from copy import deepcopy
from dataclasses import dataclass
from enum import Enum

import numpy as np

from ..domain.maneuvers import DefineBy, RepeatMode, ScanManeuver, SlewManeuver, TimingMode
from ..domain.project import Project
from ..engine.timeline import generate_solution
from .allocation import PreparedWheelAllocation, prepare_wheel_allocation
from .analysis import analyze_adcs

logger = logging.getLogger(__name__)


class OptimizationObjective(str, Enum):
    MINIMIZE_SLEW_TIME = "Minimize Slew Time"
    MAXIMIZE_SCAN_RATE = "Maximize Scan Rate"
    MAXIMIZE_NUMBER_CYCLES = "Maximize Number of Cycles"


@dataclass
class OptimizationResult:
    objective: OptimizationObjective
    maneuver_id: str
    parameter_name: str
    before_value: float
    optimized_value: float
    feasible: bool
    limiting_constraint: str
    margin_fraction: float
    optimized_project: Project
    evaluations: int


def _find_maneuver(project: Project, maneuver_id: typing.Optional[str], expected_type: type):
    choices = [m for m in project.maneuvers if isinstance(m, expected_type) and m.enabled]
    if maneuver_id:
        choices = [m for m in choices if m.id == maneuver_id]
    if not choices:
        raise ValueError(f"No enabled {expected_type.__name__} is available for optimization")
    return choices[0]


def _evaluate(
    project: Project, prepared_allocation: typing.Optional[PreparedWheelAllocation] = None
) -> tuple[bool, str, float]:
    attitude = generate_solution(project)
    adcs = analyze_adcs(
        attitude,
        project.adcs,
        project.config.boresight_axis,
        prepared_allocation=prepared_allocation,
    )
    feasible = (
        not attitude.has_errors and adcs.summary_metrics["minimum_actuator_margin_fraction"] >= 0
    )
    limit = adcs.summary_metrics["limiting_constraint"]
    assert isinstance(limit, dict)
    limiting_name = str(limit["name"])
    margin = float(limit["margin_fraction"])
    kinematic = (
        (
            "Body Rate",
            project.limits.max_body_rate_deg_s,
            float(adcs.summary_metrics["peak_body_rate_deg_s"]),
        ),
        (
            "Body Acceleration",
            project.limits.max_body_accel_deg_s2,
            float(adcs.summary_metrics["peak_body_accel_deg_s2"]),
        ),
        (
            "Body Jerk",
            project.limits.max_body_jerk_deg_s3,
            float(np.linalg.norm(attitude.body_jerk_deg_s3, axis=1).max()),
        ),
        ("Roll", project.limits.max_abs_roll_deg, float(np.abs(attitude.roll_deg).max())),
        ("Pitch", project.limits.max_abs_pitch_deg, float(np.abs(attitude.pitch_deg).max())),
        ("Yaw", project.limits.max_abs_yaw_deg, float(np.abs(attitude.yaw_deg).max())),
    )
    for name, setting, peak in kinematic:
        if setting.enabled and setting.value > 0:
            candidate_margin = 1.0 - peak / setting.value
            if candidate_margin < margin:
                limiting_name, margin = name, candidate_margin
    return feasible and not adcs.has_errors and margin >= -1e-10, limiting_name, margin


def _binary_boundary(low: float, high: float, feasible, want_minimum: bool) -> tuple[float, int]:
    evaluations = 0
    for _ in range(36):
        mid = 0.5 * (low + high)
        good = feasible(mid)
        evaluations += 1
        if good == want_minimum:
            high = mid
        else:
            low = mid
    return (high if want_minimum else low), evaluations


def optimize_project(
    project: Project,
    objective: OptimizationObjective,
    maneuver_id: typing.Optional[str] = None,
) -> OptimizationResult:
    """Optimize one scalar using deterministic feasibility evaluations."""
    working = deepcopy(project)
    working.adcs.fidelity = project.adcs.fidelity
    prepared_allocation = prepare_wheel_allocation(working.adcs.wheels)
    evaluations = 0
    if objective == OptimizationObjective.MINIMIZE_SLEW_TIME:
        maneuver = _find_maneuver(working, maneuver_id, SlewManeuver)
        before = maneuver.duration_s
        maneuver.timing_mode = TimingMode.DURATION

        def candidate(value: float) -> bool:
            nonlocal evaluations
            maneuver.duration_s = value
            working.config.duration_s = max(
                project.config.duration_s, maneuver.start_time_s + value
            )
            evaluations += 1
            try:
                return _evaluate(working, prepared_allocation)[0]
            except ValueError:
                return False

        low = max(working.config.calculation_dt_s, 1e-3)
        high = max(before, 1.0)
        while not candidate(high) and high < max(project.config.duration_s * 8, 3600.0):
            high *= 2.0
        if not candidate(high):
            raise ValueError("No feasible slew duration was found within the bounded search")
        optimized, extra = _binary_boundary(low, high, candidate, True)
        _ = extra  # candidate() owns the evaluation counter
        maneuver.duration_s = optimized
        parameter = "duration_s"
    elif objective == OptimizationObjective.MAXIMIZE_SCAN_RATE:
        maneuver = _find_maneuver(working, maneuver_id, ScanManeuver)
        before = maneuver.max_rate_deg_s
        maneuver.define_by = DefineBy.RATE

        def candidate(value: float) -> bool:
            nonlocal evaluations
            maneuver.max_rate_deg_s = value
            evaluations += 1
            try:
                return _evaluate(working, prepared_allocation)[0]
            except ValueError:
                return False

        low = max(before * 0.01, 1e-4)
        if not candidate(low):
            raise ValueError("The scan is infeasible even at the lower search rate")
        high = max(before, low * 2)
        while candidate(high) and high < 1000:
            low, high = high, high * 2
        optimized, extra = _binary_boundary(low, high, candidate, False)
        _ = extra  # candidate() owns the evaluation counter
        maneuver.max_rate_deg_s = optimized
        parameter = "max_rate_deg_s"
    else:
        maneuver = _find_maneuver(working, maneuver_id, ScanManeuver)
        before = maneuver.cycles
        maneuver.repeat_mode = RepeatMode.CYCLES
        maneuver.define_by = DefineBy.PERIOD

        def candidate_count(count: int) -> bool:
            nonlocal evaluations
            maneuver.cycles = float(count)
            available_dur = max(project.config.duration_s - maneuver.start_time_s, 1.0)
            maneuver.period_s = available_dur / max(count, 1)
            evaluations += 1
            try:
                return _evaluate(working, prepared_allocation)[0]
            except ValueError:
                return False

        best = 0
        upper = 1
        while upper <= 1000 and candidate_count(upper):
            best = upper
            upper *= 2
        upper = min(upper, 1001)
        low = best + 1
        high = upper - 1
        while low <= high:
            middle = (low + high) // 2
            if candidate_count(middle):
                best = middle
                low = middle + 1
            else:
                high = middle - 1
        if best == 0:
            raise ValueError("No feasible complete scan cycle was found")
        optimized = float(best)
        maneuver.cycles = optimized
        available_dur = max(project.config.duration_s - maneuver.start_time_s, 1.0)
        maneuver.period_s = available_dur / optimized
        parameter = "cycles"

    feasible, limiting, margin = _evaluate(working, prepared_allocation)
    evaluations += 1
    return OptimizationResult(
        objective,
        maneuver.id,
        parameter,
        float(before),
        float(optimized),
        feasible,
        limiting,
        margin,
        deepcopy(working),
        evaluations,
    )
