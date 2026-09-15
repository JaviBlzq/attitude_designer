"""Repeat core calculations and report retained/peak traced Python memory."""

from __future__ import annotations

import argparse
import gc
import tracemalloc
from collections import deque

from stk_attitude_designer.adcs.analysis import analyze_adcs
from stk_attitude_designer.domain.presets import create_preset_project
from stk_attitude_designer.engine.timeline import generate_solution


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batches", type=int, default=3)
    parser.add_argument("--recalculations", type=int, default=100)
    args = parser.parse_args()

    project = create_preset_project("EO Roll + Pitch Combined")
    project.config.duration_s = 120.0
    project.config.calculation_dt_s = 0.1
    for maneuver in project.maneuvers:
        maneuver.duration_s = project.config.duration_s

    tracemalloc.start()
    for batch in range(args.batches):
        # A length-one deque mirrors the application's replacement of its current solution.
        deque(
            (
                analyze_adcs(
                    generate_solution(project),
                    project.adcs,
                    project.config.boresight_axis,
                )
                for _ in range(args.recalculations)
            ),
            maxlen=1,
        )
        gc.collect()
        current, peak = tracemalloc.get_traced_memory()
        print(
            f"batch_{batch + 1}_current_MiB={current / 1024 / 1024:.3f} "
            f"peak_MiB={peak / 1024 / 1024:.3f}"
        )
    tracemalloc.stop()


if __name__ == "__main__":
    main()
