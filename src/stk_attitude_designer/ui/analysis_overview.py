"""Compact mission-analysis summary consuming only published solution values."""

from __future__ import annotations

from typing import Optional

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFormLayout, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..domain.mission import MissionSolution
from ..domain.project import Project


class AnalysisOverview(QWidget):
    """Professional status/metrics sheet; no solver or geometry calls live here."""

    STATUS_KEYS = ("Orbit", "Sensor", "Geometry", "FMC", "ADCS")
    METRIC_KEYS = (
        "Altitude",
        "Attitude mode",
        "Sensor",
        "Requested slowdown",
        "Achieved slowdown",
        "s_max",
        "Peak body rate",
        "Peak body torque",
        "Worst RW utilization",
        "Limiting constraint",
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("analysisOverview")
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        title = QLabel("Analysis Overview")
        title.setObjectName("pageTitle")
        title.setStyleSheet("font-size:16px; font-weight:600;")
        root.addWidget(title)

        status_box = QGroupBox("Mission status")
        status_layout = QHBoxLayout(status_box)
        self.status_labels: dict[str, QLabel] = {}
        for key in self.STATUS_KEYS:
            column = QVBoxLayout()
            name = QLabel(key.upper())
            name.setStyleSheet("color:#94a3b8; font-size:10px; font-weight:600;")
            value = QLabel("N/A")
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            value.setMinimumWidth(86)
            self.status_labels[key] = value
            column.addWidget(name)
            column.addWidget(value)
            status_layout.addLayout(column)
        status_layout.addStretch()
        root.addWidget(status_box)

        metrics_box = QGroupBox("Key engineering values")
        metrics = QFormLayout(metrics_box)
        metrics.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.metric_labels: dict[str, QLabel] = {}
        for key in self.METRIC_KEYS:
            value = QLabel("—")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.metric_labels[key] = value
            metrics.addRow(key, value)
        root.addWidget(metrics_box)
        self.empty_label = QLabel("No mission solution. Configure the mission and run Calculate.")
        self.empty_label.setStyleSheet("color:#94a3b8;")
        root.addWidget(self.empty_label)
        root.addStretch()

    @staticmethod
    def _status(label: QLabel, text: str) -> None:
        palette = {
            "PASS": ("#052e16", "#86efac", "#166534"),
            "WARNING": ("#422006", "#fde68a", "#a16207"),
            "FAIL": ("#450a0a", "#fca5a5", "#991b1b"),
            "INVALID": ("#450a0a", "#fca5a5", "#991b1b"),
            "N/A": ("#1e293b", "#94a3b8", "#475569"),
        }
        background, color, border = palette.get(text, palette["N/A"])
        label.setText(text)
        label.setStyleSheet(
            f"background:{background}; color:{color}; border:1px solid {border}; "
            "padding:3px 8px; font-weight:600;"
        )

    @staticmethod
    def _percent(value) -> str:
        try:
            return f"{100.0 * float(value):.1f}%"
        except (TypeError, ValueError):
            return "—"

    def set_solution(self, project: Project, solution: Optional[MissionSolution]) -> None:
        self.empty_label.setVisible(solution is None)
        if solution is None:
            for label in self.status_labels.values():
                self._status(label, "N/A")
            for label in self.metric_labels.values():
                label.setText("—")
            return

        self._status(
            self.status_labels["Orbit"], "PASS" if solution.orbit is not None else "INVALID"
        )
        self._status(
            self.status_labels["Sensor"],
            "PASS" if solution.mission_geometry is not None else "N/A",
        )
        for key, status in (
            ("Geometry", solution.geometry_status),
            ("FMC", solution.fmc_status),
            ("ADCS", solution.adcs_status),
        ):
            self._status(self.status_labels[key], status.value if status is not None else "N/A")

        metrics = solution.summary_metrics
        altitude = "—"
        if solution.orbit is not None:
            altitude = f"{float(np.mean(solution.orbit.alt_m)) / 1000.0:.2f} km"
        sensor_type = (
            project.sensor.sensor_type.value.replace("_", " ").title()
            if project.sensor is not None
            else "Not configured"
        )
        limiting = metrics.get("limiting_constraint")
        if isinstance(limiting, dict):
            limiting = limiting.get("name") or limiting.get("category") or "—"
        values = {
            "Altitude": altitude,
            "Attitude mode": project.program_mode.value.replace("_", " ").title(),
            "Sensor": sensor_type,
            "Requested slowdown": self._percent(metrics.get("requested_s")),
            "Achieved slowdown": self._percent(metrics.get("achieved_s")),
            "s_max": self._percent(metrics.get("s_max")),
            "Peak body rate": (
                f"{np.rad2deg(float(metrics['peak_body_rate_rad_s'])):.4g} deg/s"
                if metrics.get("peak_body_rate_rad_s") is not None
                else "—"
            ),
            "Peak body torque": (
                f"{float(metrics['peak_body_torque_Nm']):.5g} N·m"
                if metrics.get("peak_body_torque_Nm") is not None
                else "—"
            ),
            "Worst RW utilization": self._percent(
                max(
                    (
                        metrics.get("worst_rw_torque_usage"),
                        metrics.get("worst_rw_momentum_usage"),
                        metrics.get("worst_rw_rpm_usage"),
                    ),
                    key=lambda value: -1.0 if value is None else float(value),
                )
            ),
            "Limiting constraint": str(limiting or "—"),
        }
        for key, value in values.items():
            self.metric_labels[key].setText(value)
