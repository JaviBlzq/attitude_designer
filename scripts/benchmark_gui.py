"""Informational offscreen GUI redraw and actor-reuse benchmarks."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from stk_attitude_designer.domain.presets import create_preset_project  # noqa: E402
from stk_attitude_designer.engine.timeline import generate_solution  # noqa: E402
from stk_attitude_designer.ui.plot_panel import PlotPanel  # noqa: E402
from stk_attitude_designer.viewer.viewer3d import AttitudeViewer  # noqa: E402


def actor_count(viewer: AttitudeViewer) -> int:
    if viewer._plotter is None:
        return 0
    return len(viewer._plotter.renderer.actors)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rendered-updates", type=int, default=100)
    parser.add_argument("--viewer-updates", type=int, default=1000)
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    project = create_preset_project("EO Roll + Pitch Combined")
    project.config.duration_s = 5700
    project.config.calculation_dt_s = 0.1
    for maneuver in project.maneuvers:
        maneuver.duration_s = project.config.duration_s
    solution = generate_solution(project)
    times = np.linspace(0, project.config.duration_s, 1000)

    plots = PlotPanel()
    plots.resize(900, 600)
    plots.show()
    plots.set_solution(solution, project.limits)
    initially_built_pages = sum(bool(axis.lines) for axis in plots.axes)
    for page_index, canvas in enumerate(plots.canvases):
        plots.tabs.setCurrentIndex(page_index)
        canvas.draw()
    plots.tabs.setCurrentIndex(0)
    app.processEvents()
    plots.canvases[0].draw()
    line_ids = tuple(id(line) for axis in plots.axes for line in axis.lines)
    artist_count_before = sum(len(axis.get_children()) for axis in plots.axes)
    start = time.perf_counter()
    for value in times:
        plots.set_time(float(value))
    scheduled_time = time.perf_counter() - start
    start = time.perf_counter()
    for value in times[: args.rendered_updates]:
        plots.set_time(float(value))
        app.processEvents()
    rendered_time = time.perf_counter() - start
    for iteration in range(100):
        plots.tabs.setCurrentIndex(iteration % len(plots.canvases))
        app.processEvents()
    plots.tabs.setCurrentIndex(0)
    line_ids_after = tuple(id(line) for axis in plots.axes for line in axis.lines)
    artist_count_after = sum(len(axis.get_children()) for axis in plots.axes)

    viewer = AttitudeViewer()
    viewer.resize(600, 500)
    viewer.show()
    viewer.set_wheel_axes(project.adcs.wheels)
    viewer.set_solution(solution)
    actors_before = actor_count(viewer)
    actor_ids_before = (
        tuple(id(actor) for actor in viewer._plotter.renderer.actors.values())
        if viewer._plotter is not None
        else ()
    )
    start = time.perf_counter()
    for value in np.linspace(0, project.config.duration_s, args.viewer_updates):
        viewer.set_time(float(value))
    viewer_time = time.perf_counter() - start
    start = time.perf_counter()
    for _ in range(100):
        viewer.toggle_body_axes()
        viewer.toggle_body_axes()
    toggle_time = time.perf_counter() - start
    for scale in np.linspace(0.4, 3.0, 25):
        viewer.set_vector_scale(float(scale))
    viewer.update_geometry(project.adcs.geometry)
    viewer.set_wheel_axes(project.adcs.wheels)
    actors_after = actor_count(viewer)
    actor_ids_after = (
        tuple(id(actor) for actor in viewer._plotter.renderer.actors.values())
        if viewer._plotter is not None
        else ()
    )

    print(f"plot_cursor_schedule_1000_s       {scheduled_time:.6f}")
    print(f"plot_cursor_render_{args.rendered_updates}_s          {rendered_time:.6f}")
    print(f"plot_initially_built_pages          {initially_built_pages}")
    print(f"plot_line_artists_reused          {line_ids == line_ids_after}")
    print(f"plot_artist_count_before          {artist_count_before}")
    print(f"plot_artist_count_after           {artist_count_after}")
    print(f"viewer_updates_{args.viewer_updates}_s             {viewer_time:.6f}")
    print(f"viewer_actor_count_before         {actors_before}")
    print(f"viewer_actor_count_after          {actors_after}")
    print(f"viewer_actor_identities_reused    {actor_ids_before == actor_ids_after}")
    print(f"viewer_toggle_pairs_100_s         {toggle_time:.6f}")
    viewer.close()
    plots.close()


if __name__ == "__main__":
    main()
