"""Profile the representative v4 mission through the unified solve entry point.

Run from the repository root with ``python scripts/profile_mission_pipeline.py``.
The lightweight timings are five-run means; cProfile is reported separately
because deterministic-call profiling materially increases these short runtimes.
"""

from __future__ import annotations

import cProfile
import io
import pstats
import runpy
from collections import defaultdict
from time import perf_counter

import stk_attitude_designer.adcs.analysis as adcs_analysis
import stk_attitude_designer.adcs.feasibility as feasibility
import stk_attitude_designer.engine.timeline as timeline
import stk_attitude_designer.orbit.base as orbit_base
import stk_attitude_designer.pipeline.mission_pipeline as pipeline
import stk_attitude_designer.pointing.fmc_law as fmc_law
from stk_attitude_designer.domain.fmc import FMCMode
from stk_attitude_designer.ui.mission_presentation import MissionPresentationModel

timings = defaultdict(float)
calls = defaultdict(int)


def wrap(module, name: str, label: str) -> None:
    original = getattr(module, name)

    def measured(*args, **kwargs):
        started = perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            timings[label] += perf_counter() - started
            calls[label] += 1

    setattr(module, name, measured)


wrap(timeline, "build_time_array", "timebase")
wrap(pipeline, "generate_solution", "programmed_total")
wrap(orbit_base, "teme_to_ecef", "frames_teme_ecef")
wrap(orbit_base, "ecef_to_geodetic", "frames_geodetic")
wrap(orbit_base, "construct_vvlh_frame", "frames_vvlh")
wrap(pipeline.KeplerianPropagator, "propagate", "orbit_total")
wrap(pipeline.ProgrammedAttitudeLaw, "evaluate", "programmed_frame_conversion")
wrap(fmc_law, "inertial_body_kinematics", "body_kinematics")
wrap(pipeline.FMCLaw, "solve", "fmc_total")
wrap(adcs_analysis, "allocate_wheel_torque", "rw_allocation")
wrap(adcs_analysis, "integrate_wheel_states", "momentum_rpm")
wrap(feasibility, "analyze_adcs", "adcs_engine")
wrap(pipeline, "analyze_project_fmc", "adcs_total")
wrap(pipeline.MissionPipeline, "_summary", "summary")

sensor_phase = {"call": 0}
original_sensor_projection = fmc_law.project_sensor_series


def measured_sensor_projection(*args, **kwargs):
    label = "nominal_sensor_geometry" if sensor_phase["call"] == 0 else "final_sensor_geometry"
    sensor_phase["call"] += 1
    started = perf_counter()
    try:
        return original_sensor_projection(*args, **kwargs)
    finally:
        timings[label] += perf_counter() - started
        calls[label] += 1


fmc_law.project_sensor_series = measured_sensor_projection

original_attitude = pipeline.MissionAttitudeSolution


def measured_attitude(*args, **kwargs):
    started = perf_counter()
    try:
        return original_attitude(*args, **kwargs)
    finally:
        timings["final_attitude"] += perf_counter() - started
        calls["final_attitude"] += 1


pipeline.MissionAttitudeSolution = measured_attitude
factory = runpy.run_path("tests/acceptance/conftest.py")["acceptance_project"]


def run_case(name: str, mode: FMCMode) -> None:
    project = factory(mode=mode, scan=True)
    sensor_phase["call"] = 0
    pipeline.solve_mission(project)  # warm imports and caches
    timings.clear()
    calls.clear()
    repeats = 5
    totals = []
    presentation = []
    solution = None
    for _ in range(repeats):
        sensor_phase["call"] = 0
        started = perf_counter()
        solution = pipeline.solve_mission(project)
        totals.append(perf_counter() - started)
        started = perf_counter()
        MissionPresentationModel(solution)
        presentation.append(perf_counter() - started)

    mean_total = sum(totals) / repeats
    print(f"CASE {name}")
    print(
        f"duration_s={project.config.duration_s} dt_s={project.config.calculation_dt_s} "
        f"samples={len(solution.time_s)} total_mean_s={mean_total:.9f}"
    )
    for key in sorted(timings):
        mean = timings[key] / repeats
        print(
            f"{key}={mean:.9f} calls={calls[key] / repeats:.1f} "
            f"pct={100 * mean / mean_total:.3f}"
        )
    mean_presentation = sum(presentation) / repeats
    print(f"presentation={mean_presentation:.9f} pct={100 * mean_presentation / mean_total:.3f}")

    profiler = cProfile.Profile()
    sensor_phase["call"] = 0
    profiler.enable()
    pipeline.solve_mission(project)
    profiler.disable()
    stream = io.StringIO()
    pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats("cumulative").print_stats(25)
    print("CPROFILE")
    print(stream.getvalue())


if __name__ == "__main__":
    run_case("FMC_OFF", FMCMode.OFF)
    run_case("FMC_SLOWDOWN_70", FMCMode.SLOWDOWN)
