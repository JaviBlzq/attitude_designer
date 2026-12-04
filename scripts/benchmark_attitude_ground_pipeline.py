"""Reproducible Phase P2 scalar/vector mission-geometry benchmark.

Run from the repository root. Results are printed and written as structured
JSON/CSV under ``build/benchmarks``; there are intentionally no CI timing gates.
"""

from __future__ import annotations

import argparse
import csv
import json
import platform
import statistics
import time
import tracemalloc
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Tuple

import numpy as np

import stk_attitude_designer.pointing.fmc_law as fmc_module
from stk_attitude_designer.adcs.config import AdcsConfig
from stk_attitude_designer.adcs.inertia import SpacecraftInertia
from stk_attitude_designer.adcs.wheel_config import WheelGeometry
from stk_attitude_designer.domain.fmc import FMCConfig, FMCMode
from stk_attitude_designer.domain.limits import AttitudeLimits, LimitSetting
from stk_attitude_designer.domain.maneuvers import Axis, HoldManeuver, ProfileKind, ScanManeuver
from stk_attitude_designer.domain.orbit import KeplerianOrbitDefinition, OrbitDefinition, OrbitType
from stk_attitude_designer.domain.project import MissionGeometryConfig, Project, ProjectConfig
from stk_attitude_designer.domain.sensor import SensorDefinition, SensorGeometryType
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.geometry.sensor_footprint import (
    _project_sensor_series_scalar,
    project_sensor_series,
)
from stk_attitude_designer.geometry.wgs84 import WGS84_A, intersect_ray_wgs84, intersect_rays_wgs84
from stk_attitude_designer.orbit import KeplerianPropagator
from stk_attitude_designer.pipeline import solve_mission
from stk_attitude_designer.pointing import FMCLaw, ProgrammedAttitudeLaw
from stk_attitude_designer.ui.mission_presentation import MissionPresentationModel

EPOCH = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


def create_representative_project(
    *,
    duration: float = 60.0,
    step: float = 0.1,
    roll_amp: float = 6.0,
    roll_period: float = 10.0,
    pitch_offset: float = 0.0,
    fmc_mode: FMCMode = FMCMode.OFF,
    slowdown: float = 0.7,
    fov_cross: float = 1.5,
    fov_along: float = 0.5,
) -> Project:
    adcs = AdcsConfig(inertia=SpacecraftInertia(4, 5, 3))
    adcs.set_wheel_geometry(WheelGeometry.PYRAMID)
    adcs.payload.enabled = False
    for wheel in adcs.wheels:
        wheel.max_torque_Nm = 0.3
        wheel.max_momentum_Nms = 10.0
        wheel.max_speed_rpm = 100000.0
    limits = AttitudeLimits()
    limits.max_body_rate_deg_s = LimitSetting(True, 20.0)
    limits.max_body_accel_deg_s2 = LimitSetting(True, 20.0)
    limits.max_body_jerk_deg_s3 = LimitSetting(False, 100.0)
    maneuvers = [
        ScanManeuver(
            "roll_scan",
            axis=Axis.ROLL,
            min_angle_deg=-roll_amp,
            max_angle_deg=roll_amp,
            duration_s=duration,
            cycles=duration / roll_period,
            profile=ProfileKind.SINUSOIDAL,
            period_s=roll_period,
        )
    ]
    if abs(pitch_offset) > 1e-6:
        maneuvers.append(HoldManeuver("pitch_hold", duration_s=duration, pitch_deg=pitch_offset))
    end = min(45.0, duration)
    start = min(15.0, max(0.0, end - 6.0))
    transition = min(3.0, (end - start) / 2.0)
    return Project(
        config=ProjectConfig(duration_s=duration, calculation_dt_s=step),
        limits=limits,
        maneuvers=maneuvers,
        adcs=adcs,
        orbit=OrbitDefinition(
            OrbitType.KEPLERIAN,
            EPOCH,
            keplerian=KeplerianOrbitDefinition(WGS84_A + 561000, 0, 97.6, 120, 0, 0),
        ),
        sensor=SensorDefinition(
            sensor_type=SensorGeometryType.RECTANGULAR,
            fov_cross_track_deg=fov_cross,
            fov_along_track_deg=fov_along,
        ),
        fmc=FMCConfig(
            mode=fmc_mode,
            slowdown_factor=slowdown,
            start_time_s=start,
            end_time_s=end,
            transition_time_s=transition,
            max_off_nadir_deg=40,
        ),
        mission_geometry=MissionGeometryConfig(True),
    )


def _median_ms(function: Callable[[], object], repeats: int) -> Tuple[float, object]:
    values = []
    result = None
    for _ in range(repeats):
        started = time.perf_counter()
        result = function()
        values.append((time.perf_counter() - started) * 1000.0)
    return statistics.median(values), result


def _peak_mib(function: Callable[[], object]) -> float:
    tracemalloc.start()
    result = function()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del result
    return peak / 1024.0**2


@contextmanager
def _geometry_path(function) -> Iterator[None]:
    original = fmc_module.project_sensor_series
    fmc_module.project_sensor_series = function
    try:
        yield
    finally:
        fmc_module.project_sensor_series = original


def _prepared_geometry(project: Project):
    programmed = generate_solution(project, [])
    orbit = KeplerianPropagator(project.orbit.keplerian).propagate(
        programmed.time_s, project.orbit.epoch_utc
    )
    matrices = ProgrammedAttitudeLaw(programmed).evaluate(orbit)
    return orbit, matrices


def benchmark_ray_kernel(ray_count: int = 10000, repeats: int = 7) -> Dict[str, float]:
    origin = np.array([WGS84_A + 561000, 0.0, 0.0])
    ray = np.array([-1.0, 0.01, 0.005])
    origins = np.broadcast_to(origin, (ray_count, 3))
    rays = np.broadcast_to(ray, (ray_count, 3))
    scalar_ms, _ = _median_ms(
        lambda: [intersect_ray_wgs84(origin, ray) for _ in range(ray_count)], 3
    )
    vector_ms, _ = _median_ms(lambda: intersect_rays_wgs84(origins, rays), repeats)
    return {
        "ray_count": ray_count,
        "scalar_ms": scalar_ms,
        "vector_ms": vector_ms,
        "speedup": scalar_ms / vector_ms,
    }


def benchmark_size(samples: int) -> Dict[str, float]:
    duration = (samples - 1) * 0.1
    repeats = 7 if samples == 601 else 5 if samples == 3001 else 3
    scalar_repeats = 3 if samples == 601 else 1
    off = create_representative_project(duration=duration, fmc_mode=FMCMode.OFF)
    slowdown = create_representative_project(duration=duration, fmc_mode=FMCMode.SLOWDOWN)
    orbit, matrices = _prepared_geometry(off)

    project_sensor_series(orbit, off.sensor, matrices)
    solve_mission(off)
    solve_mission(slowdown)
    vector_geometry_ms, _ = _median_ms(
        lambda: project_sensor_series(orbit, off.sensor, matrices), repeats
    )
    scalar_geometry_ms, _ = _median_ms(
        lambda: _project_sensor_series_scalar(orbit, off.sensor, matrices), scalar_repeats
    )
    fmc_law = FMCLaw(slowdown.sensor, matrices, slowdown.fmc)
    vector_fmc_ms, _ = _median_ms(lambda: fmc_law.solve(orbit), repeats)
    with _geometry_path(_project_sensor_series_scalar):
        scalar_fmc_ms, _ = _median_ms(lambda: fmc_law.solve(orbit), scalar_repeats)

    off_ms, _ = _median_ms(lambda: solve_mission(off), repeats)
    slowdown_ms, _ = _median_ms(lambda: solve_mission(slowdown), repeats)
    changed = deepcopy(off)
    changed.maneuvers[0].min_angle_deg = -5.0
    changed.maneuvers[0].max_angle_deg = 5.0
    attitude_ms, attitude_solution = _median_ms(lambda: solve_mission(changed), repeats)
    presentation_ms, _ = _median_ms(
        lambda: MissionPresentationModel(attitude_solution), repeats
    )
    scalar_peak = _peak_mib(
        lambda: _project_sensor_series_scalar(orbit, off.sensor, matrices)
    )
    vector_peak = _peak_mib(lambda: project_sensor_series(orbit, off.sensor, matrices))
    return {
        "samples": samples,
        "duration_s": duration,
        "dt_s": 0.1,
        "scalar_geometry_ms": scalar_geometry_ms,
        "vector_geometry_ms": vector_geometry_ms,
        "geometry_speedup": scalar_geometry_ms / vector_geometry_ms,
        "scalar_fmc_ms": scalar_fmc_ms,
        "vector_fmc_ms": vector_fmc_ms,
        "fmc_speedup": scalar_fmc_ms / vector_fmc_ms,
        "full_solve_off_ms": off_ms,
        "full_solve_slowdown_ms": slowdown_ms,
        "attitude_update_ms": attitude_ms,
        "presentation_ms": presentation_ms,
        "scalar_geometry_peak_mib": scalar_peak,
        "vector_geometry_peak_mib": vector_peak,
    }


def _write_csv(path: Path, ray: Dict[str, float], sizes: List[Dict[str, float]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["category", "samples", "metric", "value"])
        for key, value in ray.items():
            writer.writerow(["ray_kernel", "", key, value])
        for result in sizes:
            for key, value in result.items():
                writer.writerow(["mission", result["samples"], key, value])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("build/benchmarks"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    ray = benchmark_ray_kernel()
    sizes = []
    for samples in (601, 3001, 10000):
        result = benchmark_size(samples)
        sizes.append(result)
        print(json.dumps(result, sort_keys=True), flush=True)
    combined: Dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ray_kernel": ray,
        "mission_sizes": sizes,
    }
    json_path = args.output_dir / "benchmark_attitude_ground_pipeline.json"
    csv_path = args.output_dir / "benchmark_attitude_ground_pipeline.csv"
    json_path.write_text(json.dumps(combined, indent=2), encoding="utf-8")
    _write_csv(csv_path, ray, sizes)
    print(json.dumps(ray, sort_keys=True))
    print(f"Wrote {json_path} and {csv_path}")


if __name__ == "__main__":
    main()
