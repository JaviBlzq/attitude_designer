"""Phase 7 workspace smoke tests at the specified desktop sizes."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from stk_attitude_designer.ui.main_window import MainWindow


@pytest.mark.gui
@pytest.mark.parametrize("width,height", [(1366, 768), (1920, 1080)])
def test_phase7_workspace_uses_scrollable_configuration_and_tabbed_views(qtbot, width, height):
    window = MainWindow()
    qtbot.addWidget(window)
    window.resize(width, height)
    window.show()
    qtbot.wait(50)
    assert window.width() == width
    assert window.height() == height
    assert window.left_tabs.count() == 4
    assert window.analysis_tabs.count() == 3
    assert window.analysis_tabs.tabText(2) == "2D GROUND VIEW"
    assert window.centralWidget().minimumSizeHint().width() <= width
