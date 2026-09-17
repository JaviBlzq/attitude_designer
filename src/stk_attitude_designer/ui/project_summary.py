"""Compact project summary bar for instant engineering status visibility."""

from __future__ import annotations

import typing

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from ..adcs.config import AnalysisFidelity
from ..adcs.inertia import InertiaMode
from ..adcs.solution import AdcsSolution
from ..domain.mission import MissionSolution
from ..domain.project import Project
from ..domain.solution import AttitudeSolution
from .mission_presentation import MissionPresentationModel


class ProjectSummaryWidget(QFrame):
    """Horizontal high-density telemetry bar showing mission, mass, actuators, and feasibility status."""

    def __init__(self, parent: typing.Optional[QWidget] = None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "ProjectSummaryWidget { background-color: #0b1120; border: 1px solid #1e293b; "
            "border-radius: 5px; padding: 2px 6px; } "
            "QLabel { font-size: 11px; }"
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(14)

        # 1. Mission Duration & Step
        self.lbl_mission = QLabel("Duration: 120.0 s | Step: 0.10 s")
        self.lbl_mission.setStyleSheet("color: #94a3b8; font-weight: 500;")
        layout.addWidget(self.lbl_mission)

        # 2. Spacecraft Mass & Mode
        self.lbl_spacecraft = QLabel("Mass: 100.0 kg (Manual)")
        self.lbl_spacecraft.setStyleSheet("color: #38bdf8; font-weight: 500;")
        layout.addWidget(self.lbl_spacecraft)

        # 3. Maneuvers count
        self.lbl_maneuvers = QLabel("1 Maneuver")
        self.lbl_maneuvers.setStyleSheet("color: #cbd5e1;")
        layout.addWidget(self.lbl_maneuvers)

        # 4. Reaction Wheels & Controllability
        self.lbl_wheels = QLabel("4 Wheels | Rank 3/3 OK")
        self.lbl_wheels.setStyleSheet(
            "background-color: #064e3b; color: #6ee7b7; padding: 2px 7px; border-radius: 3px; font-weight: 600;"
        )
        layout.addWidget(self.lbl_wheels)

        # 5. ADCS Feasibility Badge
        self.lbl_feasibility = QLabel("KINEMATICS ONLY")
        self.lbl_feasibility.setStyleSheet(
            "background-color: #1e293b; color: #94a3b8; padding: 2px 8px; border-radius: 3px; font-weight: 700;"
        )
        layout.addWidget(self.lbl_feasibility)

        self.lbl_geometry = QLabel("GEO N/A")
        self.lbl_fmc = QLabel("FMC N/A")
        for badge in (self.lbl_geometry, self.lbl_fmc):
            badge.setStyleSheet(
                "background-color:#334155; color:#cbd5e1; padding:2px 7px; "
                "border-radius:3px; font-weight:700;"
            )
            layout.addWidget(badge)

        self.lbl_mission_result = QLabel("Mission geometry disabled")
        self.lbl_mission_result.setWordWrap(True)
        self.lbl_mission_result.setStyleSheet("color:#94a3b8; font-size:10px;")
        layout.addWidget(self.lbl_mission_result, 1)

        layout.addStretch()

    def update_project(
        self,
        project: Project,
        solution: typing.Optional[AttitudeSolution] = None,
        adcs_solution: typing.Optional[AdcsSolution] = None,
        mission_solution: typing.Optional[MissionSolution] = None,
    ):
        # Mission
        cfg = project.config
        self.lbl_mission.setText(
            f"Duration: {cfg.duration_s:.1f} s | Step: {cfg.calculation_dt_s:.2f} s"
        )

        # Spacecraft Mass & Mode
        adcs = project.adcs
        mode_str = "Geometry" if adcs.inertia_mode == InertiaMode.GEOMETRY else "Manual"
        self.lbl_spacecraft.setText(f"Mass: {adcs.spacecraft_mass_kg:.1f} kg ({mode_str})")

        # Maneuvers
        m_count = len(project.maneuvers)
        self.lbl_maneuvers.setText(f"{m_count} Maneuver{'s' if m_count != 1 else ''}")

        # Wheels & Controllability
        enabled_wheels = [w for w in adcs.wheels if w.enabled]
        if adcs_solution is not None:
            sm = adcs_solution.summary_metrics
            controllable = sm.get("controllable", True)
            rank = sm.get("allocation_rank", 3)
            cond = float(sm.get("allocation_condition_number", 1.0))
            if not controllable or rank < 3:
                self.lbl_wheels.setText(f"UNCONTROLLABLE (Rank {rank}/3)")
                self.lbl_wheels.setStyleSheet(
                    "background-color: #7f1d1d; color: #fca5a5; padding: 2px 7px; border-radius: 3px; font-weight: 700;"
                )
            elif cond > 100:
                self.lbl_wheels.setText(f"{len(enabled_wheels)} Wheels (Cond: {cond:.0f})")
                self.lbl_wheels.setStyleSheet(
                    "background-color: #713f12; color: #fde047; padding: 2px 7px; border-radius: 3px; font-weight: 600;"
                )
            else:
                self.lbl_wheels.setText(f"{len(enabled_wheels)} Wheels | Rank {rank}/3 OK")
                self.lbl_wheels.setStyleSheet(
                    "background-color: #064e3b; color: #6ee7b7; padding: 2px 7px; border-radius: 3px; font-weight: 600;"
                )
        else:
            self.lbl_wheels.setText(f"{len(enabled_wheels)}/{len(adcs.wheels)} Wheels")
            self.lbl_wheels.setStyleSheet(
                "background-color: #1e293b; color: #cbd5e1; padding: 2px 7px; border-radius: 3px; font-weight: 500;"
            )

        # ADCS Feasibility
        if adcs.fidelity == AnalysisFidelity.KINEMATICS_ONLY:
            self.lbl_feasibility.setText("KINEMATICS ONLY")
            self.lbl_feasibility.setStyleSheet(
                "background-color: #1e293b; color: #94a3b8; padding: 2px 8px; border-radius: 3px; font-weight: 700;"
            )
        elif adcs_solution is not None:
            sm = adcs_solution.summary_metrics
            if not sm.get("controllable", True):
                self.lbl_feasibility.setText("SYSTEM UNCONTROLLABLE")
                self.lbl_feasibility.setStyleSheet(
                    "background-color: #991b1b; color: #fee2e2; padding: 2px 8px; border-radius: 3px; font-weight: 700;"
                )
            else:
                margin = float(sm.get("minimum_actuator_margin_fraction", 0.0))
                limit = sm.get("limiting_constraint", {})
                limit_name = limit.get("name", "") if isinstance(limit, dict) else ""
                warn_thresh = adcs.warning_margin_fraction
                if margin < 0:
                    self.lbl_feasibility.setText(f"WHEEL SATURATION ({margin:.1%}) [{limit_name}]")
                    self.lbl_feasibility.setStyleSheet(
                        "background-color: #991b1b; color: #fee2e2; padding: 2px 8px; border-radius: 3px; font-weight: 700;"
                    )
                elif margin < warn_thresh:
                    self.lbl_feasibility.setText(f"LOW MARGIN ({margin:.1%}) [{limit_name}]")
                    self.lbl_feasibility.setStyleSheet(
                        "background-color: #854d0e; color: #fef08a; padding: 2px 8px; border-radius: 3px; font-weight: 700;"
                    )
                else:
                    self.lbl_feasibility.setText(f"FEASIBLE (Margin: {margin:.1%})")
                    self.lbl_feasibility.setStyleSheet(
                        "background-color: #065f46; color: #a7f3d0; padding: 2px 8px; border-radius: 3px; font-weight: 700;"
                    )
        else:
            self.lbl_feasibility.setText("CALCULATING...")
            self.lbl_feasibility.setStyleSheet(
                "background-color: #1e293b; color: #38bdf8; padding: 2px 8px; border-radius: 3px; font-weight: 600;"
            )

        if mission_solution is None or not mission_solution.mission_geometry_enabled:
            badges = (("GEO N/A", "#334155"), ("FMC N/A", "#334155"))
            self.lbl_mission_result.setText("Mission geometry disabled")
        else:
            presentation = MissionPresentationModel(mission_solution)
            geometry, _, fmc = presentation.tri_state_badges
            badges = ((f"GEO {geometry.text}", geometry.color), (f"FMC {fmc.text}", fmc.color))
            self.lbl_mission_result.setText(
                f"Ground {presentation.nominal_ground_speed_str} → "
                f"{presentation.achieved_ground_speed_str} | Swath {presentation.swath_width_str} | "
                f"Limit: {presentation.limiting_constraint_str}"
            )
        for label, (text, color) in zip((self.lbl_geometry, self.lbl_fmc), badges):
            label.setText(text)
            label.setStyleSheet(
                f"background-color:{color}; color:#ffffff; padding:2px 7px; "
                "border-radius:3px; font-weight:700;"
            )
