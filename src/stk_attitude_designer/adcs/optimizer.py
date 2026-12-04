"""Bounded maximum-slowdown search using the real FMC/ADCS feasibility pipeline."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import Optional

import numpy as np

from ..domain.fmc import FMCConfig, FMCMode
from ..domain.limits import AttitudeLimits
from ..domain.orbit import OrbitStateSeries
from ..domain.sensor import SensorDefinition
from ..pointing.fmc_law import FMCLaw
from .config import AdcsConfig
from .feasibility import FeasibilityStatus, FMCFeasibilityResult, analyze_fmc_feasibility


class SlowdownSearchStatus(str, Enum):
    FULL_SLOWDOWN_FEASIBLE = "FULL_SLOWDOWN_FEASIBLE"
    NOMINAL_INFEASIBLE = "NOMINAL_INFEASIBLE"
    CONTROLLABILITY_LOSS = "CONTROLLABILITY_LOSS"
    GEOMETRY_FAILURE = "GEOMETRY_FAILURE"
    GRID_RESOLVED = "GRID_RESOLVED"
    BISECTION_CONVERGED = "BISECTION_CONVERGED"
    EVALUATION_LIMIT = "EVALUATION_LIMIT"


@dataclass(frozen=True)
class SlowdownSearchResult:
    status: SlowdownSearchStatus
    max_feasible_s: Optional[float]
    requested: FMCFeasibilityResult
    boundary: Optional[FMCFeasibilityResult]
    ground_lock: FMCFeasibilityResult
    ground_lock_meets_margin: bool
    target_margin_fraction: float
    tolerance: float
    bracket: tuple[float, float]
    evaluations: int
    samples: tuple[tuple[float, bool, float], ...]
    method: str
    message: str
    limiting_constraint: dict[str, object]


def maximum_feasible_slowdown(
    orbit: OrbitStateSeries,
    programmed_body_to_vvlh,
    sensor: SensorDefinition,
    fmc_config: FMCConfig,
    adcs_config: AdcsConfig,
    limits: Optional[AttitudeLimits] = None,
    *,
    target_margin_fraction: float = 0.15,
    tolerance: float = 0.01,
    max_evaluations: int = 128,
    max_iterations: int = 24,
    assume_monotonic: bool = False,
) -> SlowdownSearchResult:
    """Find the largest sampled feasible Slowdown factor without modifying inputs.

    Default: descending grid with spacing <= tolerance (can miss narrower islands).
    Bisection is opt-in: five full-pipeline probes must have nondecreasing constraint
    usage and valid geometry, otherwise use the grid. A failed nominal profile is
    returned explicitly; no recommendation is made for an unsafe nominal baseline.
    Ground Lock is an independent candidate under the Phase 4 acquisition contract.
    """
    if not np.isfinite(tolerance) or not 0 < tolerance <= 1:
        raise ValueError("Search tolerance must be in (0, 1]")
    if not np.isfinite(target_margin_fraction) or not 0 <= target_margin_fraction < 1:
        raise ValueError("Search margin must be in [0, 1)")
    if max_evaluations < 4 or max_iterations < 1:
        raise ValueError("Search requires at least four evaluations and one iteration")
    count = 0
    samples = {}
    failures = {}

    def solve(config):
        nonlocal count
        count += 1
        result = FMCLaw(sensor, programmed_body_to_vvlh, config).solve(orbit)
        return analyze_fmc_feasibility(result, adcs_config, limits)

    def score(report):
        return max(float(c.get("usage", 0.0)) for c in report.constraint_checks)

    def acceptable(report):
        return (
            report.combined_status != FeasibilityStatus.FAIL
            and score(report) <= 1 - target_margin_fraction + 1e-12
        )

    requested = solve(fmc_config)
    ground = (
        requested
        if fmc_config.enabled and fmc_config.mode == FMCMode.GROUND_LOCK
        else solve(replace(fmc_config, enabled=True, mode=FMCMode.GROUND_LOCK))
    )
    best = None
    best_s = None
    method = "grid"

    def candidate(s):
        nonlocal best, best_s
        report = solve(replace(fmc_config, enabled=True, mode=FMCMode.SLOWDOWN, slowdown_factor=s))
        ok = acceptable(report)
        samples[s] = (ok, score(report))
        if not ok:
            failures[s] = report.limiting_constraint
        if ok and (best_s is None or s > best_s):
            best, best_s = report, s
        return report

    def finish(status, bracket, message):
        limiting = best.limiting_constraint if best is not None else requested.limiting_constraint
        upper = [s for s in failures if s > (best_s if best_s is not None else -1)]
        if upper:
            failed_constraint = failures[min(upper)]
            if failed_constraint.get("category") in ("Geometry", "Controllability") or best is None:
                limiting = failed_constraint
        return SlowdownSearchResult(
            status,
            best_s,
            requested,
            best,
            ground,
            acceptable(ground),
            target_margin_fraction,
            tolerance,
            bracket,
            count,
            tuple((s, *samples[s]) for s in sorted(samples)),
            method,
            message,
            limiting,
        )

    zero = candidate(0.0)
    if not zero.wheel_configuration["controllable"]:
        return finish(SlowdownSearchStatus.CONTROLLABILITY_LOSS, (0, 1), "No three-axis control")
    if zero.geometry_status == FeasibilityStatus.FAIL:
        return finish(SlowdownSearchStatus.GEOMETRY_FAILURE, (0, 1), "Nominal geometry is invalid")
    if not acceptable(zero):
        return finish(
            SlowdownSearchStatus.NOMINAL_INFEASIBLE,
            (0, 1),
            "Nominal profile fails selected margin/limits",
        )
    if count >= max_evaluations:
        return finish(SlowdownSearchStatus.EVALUATION_LIMIT, (0, 1), "Evaluation budget exhausted")
    one = candidate(1.0)
    if acceptable(one):
        return finish(
            SlowdownSearchStatus.FULL_SLOWDOWN_FEASIBLE,
            (1, 1),
            "Slowdown=1 meets limits; Ground Lock reported separately",
        )
    if assume_monotonic and count + 3 <= max_evaluations:
        probes = [zero] + [candidate(s) for s in (0.25, 0.5, 0.75)] + [one]
        monotonic = all(p.geometry_status != FeasibilityStatus.FAIL for p in probes) and np.all(
            np.diff([score(p) for p in probes]) >= -1e-9
        )
        if monotonic:
            method = "bisection (caller assumption; five checked probes)"
            lo = max(s for s, (ok, _) in samples.items() if ok)
            hi = min(s for s, (ok, _) in samples.items() if not ok)
            contradicted = False
            for _ in range(max_iterations):
                if hi - lo <= tolerance:
                    return finish(
                        SlowdownSearchStatus.BISECTION_CONVERGED,
                        (lo, hi),
                        "Checked feasible lower bound",
                    )
                if count >= max_evaluations:
                    break
                midpoint = (lo + hi) / 2
                report = candidate(midpoint)
                if (
                    report.geometry_status == FeasibilityStatus.FAIL
                    or score(report) < samples[lo][1] - 1e-9
                    or score(report) > samples[hi][1] + 1e-9
                ):
                    contradicted = True
                    break
                if acceptable(report):
                    lo = midpoint
                else:
                    hi = midpoint
            if not contradicted:
                return finish(
                    SlowdownSearchStatus.EVALUATION_LIMIT,
                    (lo, hi),
                    "Bisection iteration/evaluation limit",
                )
        method = "grid (monotonic probe check failed)"
    segments = int(np.ceil(1 / tolerance))
    for i in range(segments - 1, 0, -1):
        s = i / segments
        if s not in samples:
            if count >= max_evaluations:
                return finish(
                    SlowdownSearchStatus.EVALUATION_LIMIT,
                    (best_s or 0, (i + 1) / segments),
                    "Grid evaluation budget exhausted",
                )
            candidate(s)
        if samples[s][0]:
            return finish(
                SlowdownSearchStatus.GRID_RESOLVED,
                (s, (i + 1) / segments),
                "Largest feasible grid sample; sub-grid islands not excluded",
            )
    return finish(
        SlowdownSearchStatus.GRID_RESOLVED,
        (0, 1 / segments),
        "Only nominal grid point meets selected margin",
    )
