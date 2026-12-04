"""Centralized professional engineering theme and stylesheets for STK Attitude Designer."""

from __future__ import annotations

import matplotlib as mpl
from PySide6.QtGui import QColor, QPalette

# Qt surfaces and shared visualization colors.
BG_DARK = "#1c1e22"
CANVAS_SURFACE = "#191b1e"
SURFACE_1 = "#24272c"
SURFACE_2 = "#2d3137"
SURFACE_3 = "#3b424a"
BORDER_COLOR = "#414850"

TEXT_PRIMARY = "#e4e8ec"
TEXT_SECONDARY = "#b5bec8"
TEXT_MUTED = "#969faa"

ACCENT_PRIMARY = "#365d85"
ACCENT_HOVER = "#426f9a"
ACCENT_LIGHT = "#8bb2d7"
BORDER_FOCUS = ACCENT_LIGHT

STATUS_VALID = "#9ebdaa"
STATUS_WARNING = "#d6bb84"
STATUS_ERROR = "#e0a6a3"
STATUS_INFO = ACCENT_LIGHT
VALID_SURFACE = "#293830"
WARNING_SURFACE = "#3b3327"
ERROR_SURFACE = "#402e2e"
VALID_BORDER = "#627e6c"
WARNING_BORDER = "#92794e"
ERROR_BORDER = "#a36967"

COLOR_ROLL = "#cf9395"  # Roll / p / X
COLOR_PITCH = "#8eb7a2"  # Pitch / q / Y
COLOR_YAW = ACCENT_LIGHT  # Yaw / r / Z
COLOR_AUXILIARY = "#ada2b6"
COLOR_DISCONTINUITY = STATUS_WARNING
COLOR_LIMIT = "#c5a373"


APP_STYLESHEET = f"""
QMainWindow, QDialog, QWidget#workflowRoot, QWidget[workflowPage="true"] {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
}}

QWidget {{
    color: {TEXT_PRIMARY};
    font-family: "Segoe UI", -apple-system, system-ui, Roboto, sans-serif;
    font-size: 12px;
}}

/* Top Toolbar */
QToolBar {{
    background-color: {SURFACE_1};
    border-bottom: 1px solid {BORDER_COLOR};
    padding: 3px 6px;
    spacing: 5px;
}}
QToolButton {{
    background-color: transparent;
    color: {TEXT_PRIMARY};
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 5px 9px;
    font-weight: 500;
}}
QToolButton:hover {{
    background-color: {SURFACE_2};
    border-color: {BORDER_COLOR};
}}
QToolButton:pressed {{
    background-color: {ACCENT_PRIMARY};
    color: white;
}}

/* Menu Bar */
QMenuBar {{
    background-color: {SURFACE_1};
    color: {TEXT_PRIMARY};
    border-bottom: 1px solid {BORDER_COLOR};
}}
QMenuBar::item {{
    background-color: transparent;
    padding: 4px 10px;
    border-radius: 2px;
}}
QMenuBar::item:selected {{
    background-color: {SURFACE_2};
}}
QMenu {{
    background-color: {SURFACE_1};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 2px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 2px;
}}
QMenu::item:selected {{
    background-color: {ACCENT_PRIMARY};
    color: white;
}}
QMenu::separator {{
    height: 1px;
    background-color: {BORDER_COLOR};
    margin: 4px 0px;
}}

/* Tabs */
QTabWidget::pane {{
    border: 1px solid {BORDER_COLOR};
    background-color: {SURFACE_1};
    border-radius: 2px;
}}
QTabBar {{
    background-color: {BG_DARK};
}}
QTabBar::tab {{
    background-color: {BG_DARK};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_COLOR};
    border-bottom: none;
    padding: 5px 11px;
    margin-right: 2px;
    border-top-left-radius: 2px;
    border-top-right-radius: 2px;
    font-weight: 600;
    font-size: 11px;
}}
QTabBar::tab:selected {{
    background-color: {SURFACE_1};
    color: {ACCENT_LIGHT};
    border-bottom: 1px solid {SURFACE_1};
}}
QTabBar::tab:hover:!selected {{
    background-color: {SURFACE_2};
    color: {TEXT_PRIMARY};
}}

/* Buttons */
QPushButton {{
    background-color: {SURFACE_2};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 2px;
    padding: 5px 12px;
    font-weight: 500;
}}
QPushButton:hover {{
    background-color: {SURFACE_3};
    border-color: {BORDER_FOCUS};
}}
QPushButton:pressed {{
    background-color: {ACCENT_PRIMARY};
    color: white;
}}
QPushButton:disabled {{
    background-color: {SURFACE_1};
    color: {TEXT_MUTED};
    border-color: {SURFACE_2};
}}

/* Primary Accent Button */
QPushButton#primaryButton {{
    background-color: {ACCENT_PRIMARY};
    color: white;
    font-weight: 600;
    border: 1px solid {BORDER_FOCUS};
}}
QPushButton#primaryButton:hover {{
    background-color: {ACCENT_HOVER};
}}

/* Inputs & SpinBoxes */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {SURFACE_2};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 2px;
    padding: 4px 8px;
    selection-background-color: {ACCENT_PRIMARY};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border: 1px solid {BORDER_FOCUS};
    background-color: {SURFACE_1};
}}
QComboBox QAbstractItemView {{
    background-color: {SURFACE_1};
    border: 1px solid {BORDER_COLOR};
    selection-background-color: {ACCENT_PRIMARY};
    color: {TEXT_PRIMARY};
    padding: 2px;
}}

/* CheckBoxes & RadioButtons */
QCheckBox, QRadioButton {{
    color: {TEXT_PRIMARY};
    spacing: 6px;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 15px;
    height: 15px;
    border: 1px solid {BORDER_COLOR};
    border-radius: 3px;
    background-color: {SURFACE_2};
}}
QRadioButton::indicator {{
    border-radius: 7px;
}}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background-color: {ACCENT_PRIMARY};
    border-color: {BORDER_FOCUS};
}}

/* Group Boxes */
QGroupBox {{
    background-color: {SURFACE_1};
    border: 1px solid {BORDER_COLOR};
    border-radius: 2px;
    margin-top: 15px;
    padding-top: 8px;
    padding-bottom: 8px;
    padding-left: 8px;
    padding-right: 8px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 2px 6px;
    color: {TEXT_SECONDARY};
    background-color: {SURFACE_1};
    font-size: 11px;
}}

/* Tables and trees */
QTableView, QTreeView {{
    background-color: {SURFACE_1};
    alternate-background-color: {SURFACE_2};
    border: 1px solid {BORDER_COLOR};
    gridline-color: {BORDER_COLOR};
    selection-background-color: {ACCENT_PRIMARY};
    selection-color: {TEXT_PRIMARY};
}}
QHeaderView::section, QTableCornerButton::section {{
    background-color: {SURFACE_2};
    color: {TEXT_SECONDARY};
    border: 0;
    border-right: 1px solid {BORDER_COLOR};
    border-bottom: 1px solid {BORDER_COLOR};
    padding: 3px 6px;
}}

/* Workflow navigation */
QTreeWidget#workflowNavigation {{
    background-color: {SURFACE_1};
    border: 1px solid {BORDER_COLOR};
    outline: 0;
}}
QTreeWidget#workflowNavigation::item {{
    padding: 4px 6px;
}}
QTreeWidget#workflowNavigation::item:selected {{
    background-color: {ACCENT_PRIMARY};
    color: {TEXT_PRIMARY};
}}
QTreeWidget#workflowNavigation::item:hover:!selected {{
    background-color: {SURFACE_2};
}}

/* List Widgets */
QListWidget {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER_COLOR};
    border-radius: 2px;
    padding: 2px;
}}
QListWidget::item {{
    padding: 6px 8px;
    border-radius: 2px;
    margin-bottom: 2px;
}}
QListWidget::item:selected {{
    background-color: {ACCENT_PRIMARY};
    color: white;
}}
QListWidget::item:hover:!selected {{
    background-color: {SURFACE_3};
}}

/* ScrollBars */
QScrollBar:vertical {{
    background-color: {BG_DARK};
    width: 10px;
    border-radius: 2px;
}}
QScrollBar::handle:vertical {{
    background-color: {SURFACE_3};
    min-height: 20px;
    border-radius: 2px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: {BORDER_FOCUS};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

/* Splitters */
QSplitter::handle {{
    background-color: {BG_DARK};
}}
QSplitter::handle:hover {{
    background-color: {ACCENT_LIGHT};
}}

/* Sliders */
QSlider::groove:horizontal {{
    border: 1px solid {BORDER_COLOR};
    height: 6px;
    background: {SURFACE_2};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT_PRIMARY};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    width: 14px;
    margin-top: -5px;
    margin-bottom: -5px;
    border-radius: 2px;
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT_LIGHT};
}}

/* Tooltips */
QToolTip {{
    background-color: {SURFACE_1};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    padding: 5px;
    border-radius: 2px;
}}
"""


def engineering_palette() -> QPalette:
    """Supply matching colors for widgets and viewport areas drawn by Qt."""
    roles = QPalette.ColorRole
    palette = QPalette()
    for role, color in (
        (roles.Window, BG_DARK),
        (roles.WindowText, TEXT_PRIMARY),
        (roles.Base, SURFACE_1),
        (roles.AlternateBase, SURFACE_2),
        (roles.Text, TEXT_PRIMARY),
        (roles.Button, SURFACE_2),
        (roles.ButtonText, TEXT_PRIMARY),
        (roles.Highlight, ACCENT_PRIMARY),
        (roles.HighlightedText, TEXT_PRIMARY),
    ):
        palette.setColor(role, QColor(color))
    for role in (roles.WindowText, roles.Text, roles.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(TEXT_MUTED))
    return palette


def apply_plot_theme(fig: mpl.figure.Figure, ax: mpl.axes.Axes) -> None:
    """Apply aerospace dark theme styling to Matplotlib figures."""
    fig.patch.set_facecolor(SURFACE_1)
    ax.set_facecolor(CANVAS_SURFACE)
    ax.title.set_color(TEXT_PRIMARY)
    ax.set_axisbelow(True)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9)
    ax.xaxis.label.set_color(TEXT_PRIMARY)
    ax.yaxis.label.set_color(TEXT_PRIMARY)
    for spine in ax.spines.values():
        spine.set_color(BORDER_COLOR)
    ax.grid(True, color=BORDER_COLOR, linewidth=0.5, alpha=0.65)
