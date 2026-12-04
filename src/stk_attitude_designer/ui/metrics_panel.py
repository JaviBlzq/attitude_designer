"""Engineering summary metrics and real-time profile check panel."""

from __future__ import annotations

import typing

import numpy as np
from PySide6.QtWidgets import QFormLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from ..domain.maneuvers import (
    Maneuver,
    ProfileKind,
    ScanManeuver,
    SlewManeuver,
)
from ..domain.mission import MissionSolution
from ..domain.solution import AttitudeSolution
from ..engine.timeline import scan_computed_period
from ..profiles import BangCoastBangProfile, SCurveProfile
from .analysis_overview import TIER_METRICS, tier_metrics
from .theme import (
    STATUS_ERROR,
    STATUS_VALID,
    STATUS_WARNING,
    TEXT_PRIMARY,
)


class MetricsPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # Selected Maneuver Card
        self.maneuver_box = QGroupBox("Selected Maneuver Cross-Check")
        self.m_form = QFormLayout(self.maneuver_box)
        self.m_form.setContentsMargins(8, 12, 8, 8)
        self.m_form.setSpacing(4)

        self.lbl_m_type = self._val_label("None")
        self.lbl_m_range = self._val_label("—")
        self.lbl_m_timing = self._val_label("—")
        self.lbl_m_rate = self._val_label("—")
        self.lbl_m_accel = self._val_label("—")
        self.lbl_m_phases = self._val_label("—")
        self.lbl_m_feasibility = self._val_label("—")

        self.m_form.addRow("Maneuver:", self.lbl_m_type)
        self.m_form.addRow("Range / Excursion:", self.lbl_m_range)
        self.m_form.addRow("Timing (Leg / Period):", self.lbl_m_timing)
        self.m_form.addRow("Peak Rate:", self.lbl_m_rate)
        self.m_form.addRow("Peak Accel / Jerk:", self.lbl_m_accel)
        self.m_form.addRow("Phase Breakdown:", self.lbl_m_phases)
        self.m_form.addRow("Feasibility:", self.lbl_m_feasibility)

        # Total Solution Card
        self.solution_box = QGroupBox("Overall Solution Metrics")
        self.s_form = QFormLayout(self.solution_box)
        self.s_form.setContentsMargins(8, 12, 8, 8)
        self.s_form.setSpacing(4)

        self.lbl_s_span = self._val_label("—")
        self.lbl_s_angles = self._val_label("—")
        self.lbl_s_rates = self._val_label("—")
        self.lbl_s_accels = self._val_label("—")
        self.lbl_s_status = self._val_label("—")

        self.s_form.addRow("Span / Samples:", self.lbl_s_span)
        self.s_form.addRow("Peak |Roll, Pitch, Yaw|:", self.lbl_s_angles)
        self.s_form.addRow("Peak Body Rate |ω|:", self.lbl_s_rates)
        self.s_form.addRow("Peak Body Accel |α|:", self.lbl_s_accels)
        self.s_form.addRow("Validation Status:", self.lbl_s_status)

        self.tier_labels = {}
        for name in TIER_METRICS:
            value = self._val_label("—")
            self.s_form.addRow(name, value)
            self.s_form.setRowVisible(value, False)
            self.tier_labels[name] = value

        layout.addWidget(self.maneuver_box)
        layout.addWidget(self.solution_box)
        layout.addStretch()

    def _val_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-weight: 500; font-family: Consolas, monospace;"
        )
        return lbl

    def set_maneuver(self, m: typing.Optional[Maneuver], scenario_dur: float = 120.0) -> None:
        if m is None:
            self.lbl_m_type.setText("No maneuver selected")
            self.lbl_m_range.setText("—")
            self.lbl_m_timing.setText("—")
            self.lbl_m_rate.setText("—")
            self.lbl_m_accel.setText("—")
            self.lbl_m_phases.setText("—")
            self.lbl_m_feasibility.setText("—")
            return

        self.lbl_m_type.setText(f"{m.name} ({m.type_name.upper()})")

        if isinstance(m, ScanManeuver):
            span = abs(m.max_angle_deg - m.min_angle_deg)
            self.lbl_m_range.setText(
                f"{m.min_angle_deg:+.1f}° to {m.max_angle_deg:+.1f}° (Δθ = {span:.1f}°)"
            )

            leg_dur, period = scan_computed_period(m)
            self.lbl_m_timing.setText(f"Half-cycle = {leg_dur:.2f} s | Period = {period:.2f} s")

            if m.profile in (ProfileKind.TRIANGLE, ProfileKind.LINEAR):
                self.lbl_m_rate.setText(f"{m.max_rate_deg_s:.3f} deg/s (Constant)")
                self.lbl_m_accel.setText("Ideal velocity discontinuity (δ-impulse)")
                self.lbl_m_phases.setText("Linear constant-speed sweep")
                self.lbl_m_feasibility.setText("Ideal kinematic model (reversal jump)")
                self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_WARNING}; font-weight: bold;")
            elif m.profile == ProfileKind.SINUSOIDAL:
                peak_rate = span * np.pi / period if period > 0 else 0
                peak_accel = span * (np.pi / (period / 2)) ** 2 / 2 if period > 0 else 0
                self.lbl_m_rate.setText(f"{peak_rate:.3f} deg/s (Harmonic peak)")
                self.lbl_m_accel.setText(f"{peak_accel:.4f} deg/s² (Smooth harmonic)")
                self.lbl_m_phases.setText("Harmonic cosine / sinusoid")
                self.lbl_m_feasibility.setText("Smooth continuous kinematics")
                self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")
            elif m.profile == ProfileKind.S_CURVE:
                sc = SCurveProfile(0, span, m.max_rate_deg_s, m.max_accel_deg_s2, m.max_jerk_deg_s3)
                p = sc.phase_durations
                tj, ta, tv = p[0], p[1], p[3]
                self.lbl_m_rate.setText(f"Max ≤ {m.max_rate_deg_s:.3f} deg/s")
                self.lbl_m_accel.setText(
                    f"Max ≤ {m.max_accel_deg_s2:.3f} deg/s² | Jerk ≤ {m.max_jerk_deg_s3:.3f}"
                )
                self.lbl_m_phases.setText(f"Jerk: {tj:.2f}s | Accel: {ta:.2f}s | Coast: {tv:.2f}s")
                self.lbl_m_feasibility.setText("7-Phase Jerk-Limited Feasible")
                self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")
            elif m.profile == ProfileKind.BCB:
                bcb = BangCoastBangProfile(0, span, m.max_rate_deg_s, m.max_accel_deg_s2)
                ta, tc, _ = bcb.phase_times
                self.lbl_m_rate.setText(f"Max ≤ {m.max_rate_deg_s:.3f} deg/s")
                self.lbl_m_accel.setText(f"Max ≤ {m.max_accel_deg_s2:.3f} deg/s²")
                self.lbl_m_phases.setText(f"Accel: {ta:.2f}s | Coast: {tc:.2f}s | Decel: {ta:.2f}s")
                self.lbl_m_feasibility.setText("Acceleration-Limited Feasible")
                self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")
            else:
                self.lbl_m_rate.setText(f"{m.max_rate_deg_s:.3f} deg/s")
                self.lbl_m_accel.setText(f"{m.max_accel_deg_s2:.3f} deg/s²")
                self.lbl_m_phases.setText("Multi-regime profile")
                self.lbl_m_feasibility.setText("Valid")
                self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")

        elif isinstance(m, SlewManeuver):
            span = max(abs(m.target_roll_deg), abs(m.target_pitch_deg), abs(m.target_yaw_deg))
            axes_str = ", ".join(m.axes)
            self.lbl_m_range.setText(
                f"Target: R={m.target_roll_deg:+.1f}°, P={m.target_pitch_deg:+.1f}°, Y={m.target_yaw_deg:+.1f}° ({axes_str})"
            )
            self.lbl_m_timing.setText(f"Duration = {m.duration_s:.2f} s ({m.timing_mode.value})")
            self.lbl_m_rate.setText(f"Max rate limit: {m.max_rate_deg_s:.3f} deg/s")
            self.lbl_m_accel.setText(
                f"Max accel: {m.max_accel_deg_s2:.3f} deg/s² | Jerk: {m.max_jerk_deg_s3:.3f}"
            )
            self.lbl_m_phases.setText(f"{m.profile.value}")
            self.lbl_m_feasibility.setText("Kinematically constrained slew")
            self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")
        else:
            self.lbl_m_range.setText("Station-keeping / Custom")
            self.lbl_m_timing.setText(f"Duration = {getattr(m, 'duration_s', 0):.2f} s")
            self.lbl_m_rate.setText("—")
            self.lbl_m_accel.setText("—")
            self.lbl_m_phases.setText("—")
            self.lbl_m_feasibility.setText("Active")
            self.lbl_m_feasibility.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")

    def set_solution(self, s: AttitudeSolution | MissionSolution | None) -> None:
        for name, value in tier_metrics(s).items():
            label = self.tier_labels[name]
            label.setText(value)
            self.s_form.setRowVisible(label, value != "—")
        if isinstance(s, MissionSolution):
            s = s.programmed_attitude
        if s is None:
            self.lbl_s_span.setText("No solution")
            self.lbl_s_angles.setText("—")
            self.lbl_s_rates.setText("—")
            self.lbl_s_accels.setText("—")
            self.lbl_s_status.setText("Calculation pending or failed")
            self.lbl_s_status.setStyleSheet(f"color: {STATUS_WARNING};")
            return

        n_pts = len(s.time_s)
        dt_nominal = np.median(np.diff(s.time_s)) if n_pts > 1 else 0
        self.lbl_s_span.setText(
            f"0.0 to {s.time_s[-1]:.1f} s | {n_pts} pts (dt ≈ {dt_nominal:.3f}s)"
        )

        max_r = np.max(np.abs(s.roll_deg))
        max_p = np.max(np.abs(s.pitch_deg))
        max_y = np.max(np.abs(s.yaw_deg))
        self.lbl_s_angles.setText(f"R={max_r:.2f}° | P={max_p:.2f}° | Y={max_y:.2f}°")

        norm_rates = np.linalg.norm(s.body_rate_deg_s, axis=1)
        max_rate = float(np.max(norm_rates))
        self.lbl_s_rates.setText(f"{max_rate:.3f} deg/s (|ω| peak)")

        norm_accels = np.linalg.norm(s.body_accel_deg_s2, axis=1)
        max_accel = float(np.max(norm_accels))
        self.lbl_s_accels.setText(f"{max_accel:.3f} deg/s² (|α| peak)")

        if s.has_errors:
            self.lbl_s_status.setText("Blocking Errors Present")
            self.lbl_s_status.setStyleSheet(f"color: {STATUS_ERROR}; font-weight: bold;")
        elif s.warnings:
            self.lbl_s_status.setText(f"{len(s.warnings)} Warnings (Export Allowed)")
            self.lbl_s_status.setStyleSheet(f"color: {STATUS_WARNING}; font-weight: bold;")
        else:
            self.lbl_s_status.setText("All Kinematic Constraints Met")
            self.lbl_s_status.setStyleSheet(f"color: {STATUS_VALID}; font-weight: bold;")
