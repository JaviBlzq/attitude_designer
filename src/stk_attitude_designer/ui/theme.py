"""Centralized professional engineering theme and stylesheets for STK Attitude Designer."""

from __future__ import annotations

import matplotlib as mpl

# Color palette: Clean aerospace dark slate theme
BG_DARK = "#0f172a"  # Deep slate background
SURFACE_1 = "#1e293b"  # Panel surface
SURFACE_2 = "#334155"  # Input / card surface
SURFACE_3 = "#475569"  # Elevated / border surface
BORDER_COLOR = "#334155"
BORDER_FOCUS = "#38bdf8"  # Aerospace cyan

TEXT_PRIMARY = "#f8fafc"  # Near white
TEXT_SECONDARY = "#94a3b8"  # Muted slate
TEXT_MUTED = "#64748b"

ACCENT_PRIMARY = "#0284c7"  # Sky blue
ACCENT_HOVER = "#0369a1"
ACCENT_CYAN = "#38bdf8"

STATUS_VALID = "#10b981"  # Emerald green
STATUS_WARNING = "#f59e0b"  # Amber
STATUS_ERROR = "#ef4444"  # Coral red
STATUS_INFO = "#38bdf8"

# Plot colors
COLOR_ROLL = "#f43f5e"  # Coral red (Roll / p / X)
COLOR_PITCH = "#10b981"  # Emerald teal (Pitch / q / Y)
COLOR_YAW = "#38bdf8"  # Aerospace cyan (Yaw / r / Z)
COLOR_DISCONTINUITY = "#f59e0b"
COLOR_LIMIT = "#eab308"


APP_STYLESHEET = f"""
QMainWindow, QDialog {{
    background-color: {BG_DARK};
    color: {TEXT_PRIMARY};
}}

QWidget {{
    background-color: transparent;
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
    border-radius: 4px;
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
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background-color: {SURFACE_2};
}}
QMenu {{
    background-color: {SURFACE_1};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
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
    border-radius: 6px;
}}
QTabBar::tab {{
    background-color: {BG_DARK};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER_COLOR};
    border-bottom: none;
    padding: 6px 14px;
    margin-right: 2px;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    font-weight: 600;
    font-size: 11px;
}}
QTabBar::tab:selected {{
    background-color: {SURFACE_1};
    color: {ACCENT_CYAN};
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
    border-radius: 4px;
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
    border-radius: 4px;
    padding: 4px 8px;
    selection-background-color: {ACCENT_PRIMARY};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border: 1px solid {BORDER_FOCUS};
    background-color: #1e293b;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid {BORDER_COLOR};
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
    border-radius: 8px;
}}
QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
    background-color: {ACCENT_PRIMARY};
    border-color: {BORDER_FOCUS};
}}

/* Group Boxes */
QGroupBox {{
    background-color: {SURFACE_1};
    border: 1px solid {BORDER_COLOR};
    border-radius: 6px;
    margin-top: 20px;
    padding-top: 12px;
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
    color: {ACCENT_CYAN};
    background-color: {SURFACE_1};
    border: 1px solid {BORDER_COLOR};
    border-radius: 4px;
    font-size: 11px;
}}

/* List Widgets */
QListWidget {{
    background-color: {SURFACE_2};
    border: 1px solid {BORDER_COLOR};
    border-radius: 5px;
    padding: 2px;
}}
QListWidget::item {{
    padding: 6px 8px;
    border-radius: 4px;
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
    border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background-color: {SURFACE_3};
    min-height: 20px;
    border-radius: 5px;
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
    background-color: {ACCENT_CYAN};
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
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT_CYAN};
}}

/* Tooltips */
QToolTip {{
    background-color: {SURFACE_1};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER_FOCUS};
    padding: 5px;
    border-radius: 4px;
}}
"""


def apply_plot_theme(fig: mpl.figure.Figure, ax: mpl.axes.Axes) -> None:
    """Apply aerospace dark theme styling to Matplotlib figures."""
    fig.patch.set_facecolor(SURFACE_1)
    ax.set_facecolor("#131c2a")
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9)
    ax.xaxis.label.set_color(TEXT_PRIMARY)
    ax.yaxis.label.set_color(TEXT_PRIMARY)
    for spine in ax.spines.values():
        spine.set_color(BORDER_COLOR)
    ax.grid(True, color="#233549", linestyle="--", linewidth=0.6, alpha=0.8)
