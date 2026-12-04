"""Pre-export validation and STK compliance dialog."""

from __future__ import annotations

import typing

import numpy as np
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from scipy.spatial.transform import Rotation

from ..domain.mission import MissionSolution
from ..domain.project import Project
from ..domain.solution import AttitudeSolution, Severity
from ..stk.conventions import StkConventions
from . import theme


class PreExportDialog(QDialog):
    """Shows an engineering pre-export verification summary before writing STK .a files."""

    def __init__(
        self,
        project: Project,
        solution: AttitudeSolution,
        parent: typing.Optional[QWidget] = None,
        mission_solution: typing.Optional[MissionSolution] = None,
    ):
        super().__init__(parent)
        self.project = project
        self.solution = solution
        self.mission_solution = mission_solution
        self.setWindowTitle("STK 13 Attitude Pre-Export Summary & Compliance Check")
        self.setMinimumSize(640, 560)
        self.resize(680, 620)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        header = QLabel("STK 13 Attitude File Pre-Export Verification")
        header.setStyleSheet(f"font-size: 15px; font-weight: bold; color: {theme.ACCENT_LIGHT};")
        layout.addWidget(header)

        sub = QLabel(
            "Review trajectory properties, kinematic limits, and STK 13 format compliance "
            "before generating the attitude file."
        )
        sub.setWordWrap(True)
        sub.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 12px;")
        layout.addWidget(sub)

        mode_box = QGroupBox("Attitude to export")
        mode_layout = QVBoxLayout(mode_box)
        self.programmed_radio = QRadioButton("Programmed Attitude (legacy)")
        self.programmed_radio.setChecked(True)
        self.final_radio = QRadioButton("Final Attitude (FMC-corrected)")
        final_available = bool(
            self.mission_solution is not None
            and self.mission_solution.final_attitude is not None
            and self.project.config.reference_frame.value == "VVLH"
        )
        self.final_radio.setEnabled(final_available)
        if not final_available:
            self.final_radio.setToolTip(
                "Requires a current Mission Geometry solution in the VVLH reference frame."
            )
        mode_layout.addWidget(self.programmed_radio)
        mode_layout.addWidget(self.final_radio)
        self.fmc_status_badge = QLabel(self._fmc_status_text())
        self.fmc_status_badge.setStyleSheet(
            f"color: {theme.TEXT_SECONDARY}; background:{theme.SURFACE_1}; border:1px solid {theme.SURFACE_3}; "
            "padding:4px 7px; border-radius:3px;"
        )
        mode_layout.addWidget(self.fmc_status_badge)
        self.double_fmc_warning = QLabel(
            "WARNING: Final attitude already includes FMC pointing correction. "
            "Do not apply additional FMC in STK."
        )
        self.double_fmc_warning.setWordWrap(True)
        self.double_fmc_warning.setStyleSheet(
            f"color:{theme.STATUS_WARNING}; background:{theme.WARNING_SURFACE}; border:1px solid {theme.WARNING_BORDER}; padding:6px;"
        )
        self.double_fmc_warning.setVisible(False)
        mode_layout.addWidget(self.double_fmc_warning)
        self.selected_validation_label = QLabel()
        mode_layout.addWidget(self.selected_validation_label)
        layout.addWidget(mode_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget()
        c_layout = QVBoxLayout(container)
        c_layout.setSpacing(12)
        c_layout.setContentsMargins(0, 0, 0, 0)

        # 1. Trajectory Summary
        t_box, t_layout = self._create_card("Trajectory Summary")
        num_points = len(self.solution.time_s)
        duration = self.solution.time_s[-1] - self.solution.time_s[0] if num_points > 1 else 0.0
        step = self.project.config.calculation_dt_s
        est_bytes = num_points * 75
        size_str = (
            f"{est_bytes / 1024:.1f} KB"
            if est_bytes < 1024 * 1024
            else f"{est_bytes / (1024 * 1024):.2f} MB"
        )

        t_layout.addWidget(self._prop_row("Project Name", self.project.config.project_name))
        t_layout.addWidget(
            self._prop_row(
                "Time Span",
                f"{self.solution.time_s[0]:.2f} s to {self.solution.time_s[-1]:.2f} s ({duration:.2f} s total)",
            )
        )
        t_layout.addWidget(
            self._prop_row("Sample Step (dt)", f"{step:.4g} s ({1.0 / step:.1f} Hz)")
        )
        t_layout.addWidget(self._prop_row("Attitude Points", f"{num_points:,} samples"))
        t_layout.addWidget(self._prop_row("Est. File Size", size_str))
        c_layout.addWidget(t_box)

        # 2. STK 13 Compliance Checklist
        stk_box, stk_layout = self._create_card("STK 13 Format Compliance")
        stk_layout.addWidget(
            self._check_item(
                "Euler Rotation Sequence: STK 321 Yaw-Pitch-Roll (Z-Y-X extrinsic)", True
            )
        )
        stk_layout.addWidget(
            self._check_item("Coordinate Transformation: Reference Frame to Body Frame", True)
        )
        stk_layout.addWidget(
            self._check_item(
                "Quaternion Ordering: Scalar-Last (q1, q2, q3, q4 where q4 is scalar)", True
            )
        )

        # Check quaternion normalization error
        q_norm = np.linalg.norm(self.solution.quaternion_stk, axis=1)
        max_norm_err = float(np.max(np.abs(q_norm - 1.0)))
        norm_ok = max_norm_err < 1e-6
        stk_layout.addWidget(
            self._check_item(
                f"Quaternion Normalization: Unit length (max |‖q‖ - 1| = {max_norm_err:.2e})",
                norm_ok,
            )
        )

        # Check monotonic timestamps
        dt_arr = np.diff(self.solution.time_s)
        is_monotonic = bool(np.all(dt_arr > 0))
        stk_layout.addWidget(
            self._check_item("Time Monotonicity: Strictly increasing timestamps", is_monotonic)
        )
        c_layout.addWidget(stk_box)

        # 3. Kinematic Limits Verification
        lim_box, lim_layout = self._create_card("Kinematic Limits & Margins")

        has_err = any(v.severity == Severity.ERROR for v in self.solution.constraint_violations)
        has_warn = bool(self.solution.warnings)

        max_total_rate = float(np.max(np.linalg.norm(self.solution.body_rate_deg_s, axis=1)))
        max_total_accel = float(np.max(np.linalg.norm(self.solution.body_accel_deg_s2, axis=1)))
        max_roll = float(np.max(np.abs(self.solution.roll_deg)))
        max_pitch = float(np.max(np.abs(self.solution.pitch_deg)))
        max_yaw = float(np.max(np.abs(self.solution.yaw_deg)))

        # Limit checks
        lim_layout.addWidget(
            self._limit_row(
                "Peak Body Rate ‖ω‖",
                max_total_rate,
                self.project.limits.max_body_rate_deg_s.value
                if self.project.limits.max_body_rate_deg_s.enabled
                else None,
                "deg/s",
            )
        )
        lim_layout.addWidget(
            self._limit_row(
                "Peak Body Accel ‖α‖",
                max_total_accel,
                self.project.limits.max_body_accel_deg_s2.value
                if self.project.limits.max_body_accel_deg_s2.enabled
                else None,
                "deg/s²",
            )
        )
        lim_layout.addWidget(
            self._limit_row(
                "Peak |Roll| Angle",
                max_roll,
                self.project.limits.max_abs_roll_deg.value
                if self.project.limits.max_abs_roll_deg.enabled
                else None,
                "deg",
            )
        )
        lim_layout.addWidget(
            self._limit_row(
                "Peak |Pitch| Angle",
                max_pitch,
                self.project.limits.max_abs_pitch_deg.value
                if self.project.limits.max_abs_pitch_deg.enabled
                else None,
                "deg",
            )
        )
        lim_layout.addWidget(
            self._limit_row(
                "Peak |Yaw| Angle",
                max_yaw,
                self.project.limits.max_abs_yaw_deg.value
                if self.project.limits.max_abs_yaw_deg.enabled
                else None,
                "deg",
            )
        )
        c_layout.addWidget(lim_box)

        # 4. Warnings and Discontinuities
        from ..domain.solution import EventType

        disc_events = [e for e in self.solution.events if e.type == EventType.IDEAL_DISCONTINUITY]
        if self.solution.warnings or disc_events:
            w_box, w_layout = self._create_card("Discontinuities & Observations")
            if disc_events:
                w_layout.addWidget(
                    QLabel(
                        f"{len(disc_events)} profile transition discontinuity/discontinuities detected."
                    )
                )
            for w in self.solution.warnings[:5]:
                lbl = QLabel(f"• {w}")
                lbl.setWordWrap(True)
                lbl.setStyleSheet(f"color: {theme.WARNING_BORDER}; font-size: 11px;")
                w_layout.addWidget(lbl)
            if len(self.solution.warnings) > 5:
                w_layout.addWidget(
                    QLabel(f"... and {len(self.solution.warnings) - 5} more warnings.")
                )
            c_layout.addWidget(w_box)

        scroll.setWidget(container)
        layout.addWidget(scroll)

        # Overall Status Banner
        status_frame = QFrame()
        status_frame.setObjectName("statusFrame")
        s_layout = QHBoxLayout(status_frame)
        s_layout.setContentsMargins(12, 8, 12, 8)
        if has_err:
            status_frame.setStyleSheet(
                f"QFrame#statusFrame {{ background-color: {theme.ERROR_SURFACE}; border: 1px solid {theme.ERROR_BORDER}; border-radius: 4px; }}"
            )
            s_label = QLabel(
                "LIMIT VIOLATIONS DETECTED: Kinematic limits are exceeded. Exporting may produce physically infeasible attitude for your spacecraft."
            )
            s_label.setStyleSheet(f"color: {theme.STATUS_ERROR}; font-weight: bold; font-size: 11px;")
        elif has_warn:
            status_frame.setStyleSheet(
                f"QFrame#statusFrame {{ background-color: {theme.WARNING_SURFACE}; border: 1px solid {theme.WARNING_BORDER}; border-radius: 4px; }}"
            )
            s_label = QLabel(
                "WARNINGS PRESENT: Attitude profile has warnings. Verify discontinuities or coupling before flight."
            )
            s_label.setStyleSheet(f"color: {theme.STATUS_WARNING}; font-weight: bold; font-size: 11px;")
        else:
            status_frame.setStyleSheet(
                f"QFrame#statusFrame {{ background-color: {theme.VALID_SURFACE}; border: 1px solid {theme.VALID_BORDER}; border-radius: 4px; }}"
            )
            s_label = QLabel(
                "LOCAL CHECKS PASSED: No sampled kinematic violations. STK import and mission feasibility require independent verification."
            )
            s_label.setStyleSheet(f"color: {theme.STATUS_VALID}; font-weight: bold; font-size: 11px;")
        s_label.setWordWrap(True)
        s_layout.addWidget(s_label)
        layout.addWidget(status_frame)

        # Buttons
        buttons = QDialogButtonBox()
        self.proceed_btn = buttons.addButton(
            "Proceed with STK Export…", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.proceed_btn.setStyleSheet(
            f"background-color: {theme.ACCENT_PRIMARY}; color: #ffffff; font-weight: bold; padding: 6px 16px; border-radius: 4px;"
        )
        cancel_btn = buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        cancel_btn.setStyleSheet("padding: 6px 14px;")

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.programmed_radio.toggled.connect(self._refresh_export_mode)
        self.final_radio.toggled.connect(self._refresh_export_mode)
        self._refresh_export_mode()

    @property
    def export_final_attitude(self) -> bool:
        """Whether the user explicitly selected the FMC-composed export path."""
        return self.final_radio.isChecked()

    def _selected_arrays(self) -> tuple[np.ndarray, np.ndarray]:
        if self.export_final_attitude:
            if self.mission_solution is None or self.mission_solution.final_attitude is None:
                raise ValueError("Final mission attitude is unavailable")
            final = self.mission_solution.final_attitude
            return (
                final.time_s,
                StkConventions.to_stk_quaternions(
                    # The stored quaternion maps body to VVLH; the convention
                    # adapter performs the required reference-to-body inverse.
                    Rotation.from_quat(final.quaternion_xyzw)
                ),
            )
        return self.solution.time_s, self.solution.quaternion_stk

    def _refresh_export_mode(self) -> None:
        self.double_fmc_warning.setVisible(self.export_final_attitude)
        try:
            time_s, quaternions = self._selected_arrays()
            norm_error = float(np.max(np.abs(np.linalg.norm(quaternions, axis=1) - 1.0)))
            monotonic = bool(len(time_s) > 1 and np.all(np.diff(time_s) > 0))
            valid = norm_error < 1e-6 and monotonic
            self.selected_validation_label.setText(
                f"Selected profile: {'PASS' if valid else 'FAIL'} · "
                f"max quaternion norm error {norm_error:.2e} · "
                f"timestamps {'monotonic' if monotonic else 'invalid'}"
            )
            self.selected_validation_label.setStyleSheet(
                f"color: {theme.STATUS_VALID if valid else theme.STATUS_ERROR}; font-weight:bold;"
            )
            self.proceed_btn.setEnabled(valid)
        except (TypeError, ValueError) as exc:
            self.selected_validation_label.setText(f"Selected profile: FAIL · {exc}")
            self.selected_validation_label.setStyleSheet(f"color:{theme.STATUS_ERROR}; font-weight:bold;")
            self.proceed_btn.setEnabled(False)

    def _fmc_status_text(self) -> str:
        if self.mission_solution is None or self.mission_solution.fmc_status is None:
            return "FMC status: unavailable"
        status = self.mission_solution.fmc_status.value
        return f"FMC status: {status}"

    def _create_card(self, title: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("cardFrame")
        frame.setStyleSheet(
            f"QFrame#cardFrame {{ background-color: {theme.SURFACE_1}; border: 1px solid {theme.SURFACE_2}; border-radius: 2px; padding: 10px; }}"
        )
        t_label = QLabel(title)
        t_label.setStyleSheet(
            f"font-weight: bold; color: {theme.ACCENT_LIGHT}; font-size: 12px; margin-bottom: 4px;"
        )
        vbox = QVBoxLayout(frame)
        vbox.setContentsMargins(8, 8, 8, 8)
        vbox.setSpacing(6)
        vbox.addWidget(t_label)
        return frame, vbox

    def _prop_row(self, label: str, value: str) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 11px;")
        val = QLabel(value)
        val.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-family: monospace; font-size: 11px;")
        h.addWidget(lbl)
        h.addStretch()
        h.addWidget(val)
        return row

    def _check_item(self, text: str, ok: bool) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        icon = QLabel("Pass" if ok else "Fail")
        icon.setStyleSheet(
            f"color: {theme.VALID_BORDER if ok else theme.ERROR_BORDER}; font-weight: bold; font-size: 12px;"
        )
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {theme.TEXT_PRIMARY}; font-size: 11px;")
        h.addWidget(icon)
        h.addWidget(lbl)
        h.addStretch()
        return row

    def _limit_row(
        self, label: str, val: float, limit: typing.Optional[float], unit: str
    ) -> QWidget:
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {theme.TEXT_SECONDARY}; font-size: 11px;")
        h.addWidget(lbl)
        h.addStretch()

        val_str = f"{val:7.3f} {unit}"
        if limit is not None:
            exceeded = val > limit + 1e-6
            status_str = f"vs max {limit:.3f} {unit}"
            badge = QLabel(
                f"VIOLATION ({val_str} {status_str})"
                if exceeded
                else f"OK ({val_str} {status_str})"
            )
            badge.setStyleSheet(
                f"color: {theme.ERROR_BORDER if exceeded else theme.VALID_BORDER}; font-family: monospace; font-size: 11px; font-weight: bold;"
            )
            h.addWidget(badge)
        else:
            val_lbl = QLabel(f"{val_str} (no limit)")
            val_lbl.setStyleSheet(f"color: {theme.TEXT_MUTED}; font-family: monospace; font-size: 11px;")
            h.addWidget(val_lbl)
        return row
