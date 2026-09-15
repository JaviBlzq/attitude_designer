"""Repeatable core-performance benchmarks for STK Attitude Designer.

Timings are medians from ``time.perf_counter`` and are informational: this is not
a test suite. Run from the repository root with the project virtual environment.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import tracemalloc
import typing
from collections.abc import Callable
from pathlib import Path

import numpy as np

from stk_attitude_designer.adcs.analysis import analyze_adcs
from stk_attitude_designer.adcs.monte_carlo import (
    DistributionSpec,
    DistributionType,
    MonteCarloConfig,
    run_monte_carlo,
)
from stk_attitude_designer.adcs.optimization import (
    OptimizationObjective,
    optimize_project,
)
from stk_attitude_designer.domain.maneuvers import (
    ProfileKind,
    SlewManeuver,
    TimingMode,
)
from stk_attitude_designer.domain.presets import create_preset_project
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.engine.rotations import (
    unwrap_quaternion_signs,
    ypr321_to_body_to_reference,
)
from stk_attitude_designer.engine.timeline import generate_solution


def median_seconds(function: Callable[[], object], repeats: int, warmups: int = 1) -> float:
    for _ in range(warmups):
        function()
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        function()
        samples.append(time.perf_counter() - start)
    return statistics.median(samples)


def representative_project(duration_s: float, dt_s: float) -> Project:
    project = create_preset_project("EO Roll + Pitch Combined")
    project.config.duration_s = duration_s
    project.config.calculation_dt_s = dt_s
    for maneuver in project.maneuvers:
        maneuver.duration_s = duration_s
    return project


def optimization_project() -> Project:
    maneuver = SlewManeuver(
        "Benchmark slew",
        target_roll_deg=3,
        axes=["Roll"],
        profile=ProfileKind.S_CURVE,
        timing_mode=TimingMode.DURATION,
        duration_s=10,
        max_rate_deg_s=5,
        max_accel_deg_s2=5,
        max_jerk_deg_s3=5,
    )
    project = Project(ProjectConfig(duration_s=20, calculation_dt_s=0.2), maneuvers=[maneuver])
    for wheel in project.adcs.wheels:
        wheel.max_torque_Nm = 10
        wheel.max_momentum_Nms = 100
        wheel.max_speed_rpm = 1e8
    return project


def quaternion_inputs(count: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    phase = np.linspace(0, 30 * np.pi, count)
    roll = 35 * np.sin(phase * 0.71)
    pitch = 70 * np.sin(phase * 0.37)
    yaw = np.rad2deg(np.unwrap(np.deg2rad(170 * np.sin(phase * 0.19))))
    quaternions = ypr321_to_body_to_reference(roll, pitch, yaw).as_quat()
    quaternions[1::3] *= -1
    quaternions[2::7] *= -1
    return roll, pitch, yaw, quaternions


def peak_memory_bytes(function: Callable[[], object]) -> int:
    tracemalloc.start()
    function()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


def run_benchmarks(include_memory: bool = False) -> dict[str, typing.Union[float, int]]:
    results: dict[str, typing.Union[float, int]] = {}
    for duration, dt, label in (
        (120.0, 0.1, "scenario_120s_dt_0.1"),
        (600.0, 0.05, "scenario_600s_dt_0.05"),
        (5700.0, 0.1, "scenario_5700s_dt_0.1"),
    ):
        project = representative_project(duration, dt)
        attitude = generate_solution(project)
        repeats = 9 if duration <= 120 else 5 if duration <= 600 else 3
        results[f"{label}_samples"] = len(attitude.time_s)
        results[f"{label}_attitude_s"] = median_seconds(
            lambda project=project: generate_solution(project), repeats
        )
        results[f"{label}_adcs_s"] = median_seconds(
            lambda attitude=attitude, project=project: analyze_adcs(
                attitude, project.adcs, project.config.boresight_axis
            ),
            repeats,
        )
        results[f"{label}_pipeline_s"] = median_seconds(
            lambda project=project: analyze_adcs(
                generate_solution(project), project.adcs, project.config.boresight_axis
            ),
            repeats,
        )

    for count in (1_000, 10_000, 57_001, 100_000):
        roll, pitch, yaw, quaternions = quaternion_inputs(count)
        repeats = 15 if count <= 10_000 else 7
        results[f"quaternion_conversion_{count}_s"] = median_seconds(
            lambda roll=roll, pitch=pitch, yaw=yaw: ypr321_to_body_to_reference(
                roll, pitch, yaw
            ),
            repeats,
        )
        results[f"quaternion_unwrap_{count}_s"] = median_seconds(
            lambda quaternions=quaternions: unwrap_quaternion_signs(quaternions), repeats
        )

    opt_project = optimization_project()
    results["optimization_s"] = median_seconds(
        lambda: optimize_project(opt_project, OptimizationObjective.MINIMIZE_SLEW_TIME), 5
    )

    mc_project = representative_project(120.0, 0.2)
    mc_attitude = generate_solution(mc_project)
    uncertainty = {
        "Ixx": DistributionSpec(DistributionType.NORMAL, 0.1),
        "wheel_torque_capability": DistributionSpec(DistributionType.UNIFORM, 0.05),
        "disturbance_torque": DistributionSpec(DistributionType.NORMAL, 0.1),
    }
    for runs, repeats in ((10, 5), (100, 3), (500, 1), (1000, 1)):
        config = MonteCarloConfig(runs, 24680, uncertainty)

        def operation(config=config):
            return run_monte_carlo(
                mc_attitude, mc_project.adcs, config, mc_project.config.boresight_axis
            )

        results[f"monte_carlo_{runs}_s"] = median_seconds(operation, repeats)
        if include_memory and runs in (100, 500):
            results[f"monte_carlo_{runs}_peak_bytes"] = peak_memory_bytes(operation)
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", type=Path, help="Optionally write the results as JSON")
    parser.add_argument("--memory", action="store_true", help="Measure selected tracemalloc peaks")
    args = parser.parse_args()
    results = run_benchmarks(args.memory)
    for name, value in results.items():
        if name.endswith("_bytes"):
            print(f"{name:48s} {value / 1024 / 1024:10.3f} MiB")
        elif name.endswith("_samples"):
            print(f"{name:48s} {value:10d}")
        else:
            print(f"{name:48s} {value * 1000:10.3f} ms")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
