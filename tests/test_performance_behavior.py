import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

from stk_attitude_designer.domain.presets import create_preset_project
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.ui.plot_panel import PlotPanel
from stk_attitude_designer.viewer.viewer3d import AttitudeViewer


@pytest.mark.gui
def test_plot_pages_are_lazy_and_cursor_artist_is_reused(qtbot):
    project = create_preset_project("EO Roll + Pitch Combined")
    solution = generate_solution(project)
    panel = PlotPanel()
    qtbot.addWidget(panel)
    panel.show()
    panel.set_solution(solution, project.limits)
    panel.canvases[0].draw()

    cursor = panel.cursors[0]
    active_line_ids = tuple(id(line) for line in panel.axes[0].lines)
    assert cursor is not None
    assert not panel.axes[1].lines
    for value in np.linspace(0, solution.time_s[-1], 100):
        panel.set_time(float(value))
    assert panel.cursors[0] is cursor
    assert tuple(id(line) for line in panel.axes[0].lines) == active_line_ids

    panel.tabs.setCurrentIndex(1)
    panel.canvases[1].draw()
    assert panel.axes[1].lines
    assert panel.cursors[1].get_xdata()[0] == pytest.approx(solution.time_s[-1])


@pytest.mark.gui
def test_viewer_playback_and_visibility_reuse_static_actors(qtbot):
    project = create_preset_project("EO Roll + Pitch Combined")
    solution = generate_solution(project)
    viewer = AttitudeViewer()
    qtbot.addWidget(viewer)
    viewer.show()
    if viewer._plotter is None:
        pytest.skip("PyVista backend unavailable")
    viewer.set_wheel_axes(project.adcs.wheels)
    viewer.set_solution(solution)
    actors_before = tuple(viewer._plotter.renderer.actors.values())
    identities_before = tuple(id(actor) for actor in actors_before)
    for value in np.linspace(0, solution.time_s[-1], 100):
        viewer.set_time(float(value))
    viewer.toggle_body_axes()
    viewer.toggle_body_axes()
    viewer.set_vector_scale(1.7)
    assert viewer.current_time_s == pytest.approx(solution.time_s[-1])
    viewer.update_geometry(project.adcs.geometry)
    viewer.set_wheel_axes(project.adcs.wheels)
    actors_after = tuple(viewer._plotter.renderer.actors.values())
    assert tuple(id(actor) for actor in actors_after) == identities_before
