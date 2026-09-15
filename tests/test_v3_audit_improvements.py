"""Comprehensive tests for v3 audit improvements:

1. Spacecraft mass and geometry inertia estimation (Mode A vs Mode B)
2. Parallel-axis theorem and analytical inertia validation
3. Single source of truth between 3D model and geometry
4. Reaction wheel sizing helper and margin estimation
5. Graceful rank deficiency and controllability loss handling
6. Scan cycles optimization available duration fix (BUG-OPT-01)
7. UI components: ProjectSummaryWidget, InertiaPanel, WheelPanel
"""

import numpy as np
import pytest

from stk_attitude_designer.adcs.allocation import allocate_wheel_torque
from stk_attitude_designer.adcs.analysis import analyze_adcs, wheel_requirements_estimate
from stk_attitude_designer.adcs.config import AdcsConfig, AnalysisFidelity
from stk_attitude_designer.adcs.inertia import (
    InertiaMode,
    SpacecraftGeometry,
    SpacecraftInertia,
    estimate_inertia_from_geometry,
)
from stk_attitude_designer.adcs.optimization import OptimizationObjective, optimize_project
from stk_attitude_designer.adcs.solution import AdcsEventType
from stk_attitude_designer.adcs.wheel_config import pyramid_four_wheels
from stk_attitude_designer.domain.maneuvers import Axis, HoldManeuver, ScanManeuver, SlewManeuver
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.domain.solution import Severity
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.viewer.model_loader import build_newspace_spacecraft, load_model


def test_spacecraft_geometry_inertia_estimation_analytical():
    """Verify rectangular prism + 2 solar wings inertia matching analytical mechanics."""
    geom = SpacecraftGeometry(
        mass_kg=100.0,
        bus_x_m=0.8,
        bus_y_m=0.6,
        bus_z_m=0.7,
        solar_array_length_m=0.8,
        solar_array_width_m=0.4,
        solar_array_thickness_m=0.02,
        solar_array_mass_fraction=0.12,
    )
    est = estimate_inertia_from_geometry(geom)

    # Hand-derived analytical checks:
    # Mass bus = 88 kg, Mass SA = 12 kg (6 kg per wing)
    # Bus Ixx = (88/12) * (0.6^2 + 0.7^2) = (88/12) * (0.36 + 0.49) = 7.3333 * 0.85 = 6.2333 kg*m^2
    # Bus Iyy = (88/12) * (0.8^2 + 0.7^2) = (88/12) * (0.64 + 0.49) = 7.3333 * 1.13 = 8.2867 kg*m^2
    # Bus Izz = (88/12) * (0.8^2 + 0.6^2) = (88/12) * (0.64 + 0.36) = 7.3333 * 1.00 = 7.3333 kg*m^2
    # dy for wings = Ly/2 + SOLAR_YOKE_LENGTH_M + Lp/2 = 0.3 + 0.06 + 0.4 = 0.76 m
    # Wing Ixx_sa = 2 * [(6/12)*(0.8^2 + 0.02^2) + 6 * 0.76^2] = 2 * [0.3202 + 3.4656] = 7.5716 kg*m^2
    # Wing Iyy_sa = 2 * [(6/12)*(0.02^2 + 0.4^2)] = 2 * [0.5 * 0.1604] = 0.1604 kg*m^2
    # Wing Izz_sa = 2 * [(6/12)*(0.4^2 + 0.8^2) + 6 * 0.76^2] = 2 * [0.4000 + 3.4656] = 7.7312 kg*m^2
    # Total Ixx approx 6.2333 + 7.5716 = 13.8049
    # Total Iyy approx 8.2867 + 0.1604 = 8.4471
    # Total Izz approx 7.3333 + 7.7312 = 15.0645
    assert 13.7 < est.ixx_kgm2 < 13.9
    assert 8.3 < est.iyy_kgm2 < 8.6
    assert 14.9 < est.izz_kgm2 < 15.2
    assert est.ixy_kgm2 == 0.0
    assert est.ixz_kgm2 == 0.0
    assert est.iyz_kgm2 == 0.0

    # Ensure estimated matrix is positive definite
    mat = est.matrix()
    assert mat.shape == (3, 3)
    eigvals = np.linalg.eigvals(mat)
    assert np.all(eigvals > 0)


def test_effective_inertia_mode_switching():
    """Verify AdcsConfig returns geometry inertia in GEOMETRY mode and manual in MANUAL mode."""
    config = AdcsConfig(
        spacecraft_mass_kg=150.0,
        inertia_mode=InertiaMode.MANUAL,
        inertia=SpacecraftInertia(ixx_kgm2=25.0, iyy_kgm2=20.0, izz_kgm2=18.0),
    )
    # Mode A: Manual
    assert config.effective_inertia().ixx_kgm2 == 25.0

    # Mode B: Geometry
    config.inertia_mode = InertiaMode.GEOMETRY
    eff = config.effective_inertia()
    assert eff.ixx_kgm2 != 25.0
    # Scaled with 150 kg mass
    assert eff.ixx_kgm2 > 15.0


def test_newspace_procedural_spacecraft_model_generation():
    """Verify realistic 100 kg newspace satellite mesh builds properly from geometry."""
    geom = SpacecraftGeometry(mass_kg=100.0, bus_x_m=0.8, bus_y_m=0.6, bus_z_m=0.7)
    mesh = build_newspace_spacecraft(geom)
    assert mesh.n_points > 200
    assert mesh.n_cells > 200

    # Bounds must match or exceed bus + deployables
    bounds = mesh.bounds
    # Along Y, wings extend beyond +/- 0.3 + 0.8 = +/- 1.1m
    assert bounds[2] < -1.0  # -Y wing
    assert bounds[3] > 1.0   # +Y wing
    # Along +Z, payload telescope barrel extends above +0.35 + 0.35 = 0.7m
    assert bounds[5] > 0.65  # +Z payload baffle

    loaded, warning = load_model("", geom)
    assert warning is None
    assert loaded.n_points == mesh.n_points


def test_reaction_wheel_requirements_estimate():
    """Verify sizing helper calculates peak required and recommended torque, momentum, speed."""
    project = Project(
        config=ProjectConfig(duration_s=60.0, calculation_dt_s=0.1),
        maneuvers=[
            HoldManeuver("Hold", duration_s=10.0),
            SlewManeuver("Slew", duration_s=20.0, target_roll_deg=30.0, target_pitch_deg=10.0),
            HoldManeuver("Hold 2", duration_s=30.0),
        ],
    )
    solution = generate_solution(project)
    config = AdcsConfig(fidelity=AnalysisFidelity.PRELIMINARY_ADCS)

    sizing = wheel_requirements_estimate(solution, config, margin_fraction=0.25)
    assert sizing["controllable"] is True
    assert sizing["rank"] == 3
    assert sizing["peak_torque_Nm"] > 0.0
    assert sizing["peak_momentum_Nms"] > 0.0
    assert sizing["peak_speed_rpm"] > 0.0

    peak_t = sizing["peak_torque_Nm"]
    assert np.isclose(sizing["margin_20"]["torque_Nm"], peak_t * 1.20)
    assert np.isclose(sizing["margin_30"]["torque_Nm"], peak_t * 1.30)
    assert np.isclose(sizing["custom_margin"]["torque_Nm"], peak_t * 1.25)


def test_controllability_loss_graceful_handling():
    """Verify rank-deficient reaction wheel systems do not crash, report controllable=False with ERROR event."""
    wheels = pyramid_four_wheels()
    # Disable 2 wheels so only 2 remain (cannot span 3D body space)
    wheels[0].enabled = False
    wheels[1].enabled = False

    torque, diag = allocate_wheel_torque(np.array([[0.01, 0.02, 0.03]]), wheels, strict=False)
    assert not diag.controllable
    assert diag.rank < 3
    assert np.all(torque == 0.0)

    # Full ADCS pipeline with deficient wheels
    project = Project(
        config=ProjectConfig(duration_s=30.0, calculation_dt_s=0.2),
        maneuvers=[HoldManeuver("Hold", duration_s=30.0)],
    )
    solution = generate_solution(project)
    config = AdcsConfig(fidelity=AnalysisFidelity.PRELIMINARY_ADCS, wheels=wheels)

    # Must complete without unhandled exception
    adcs_sol = analyze_adcs(solution, config)
    assert adcs_sol.summary_metrics["controllable"] is False
    assert adcs_sol.has_errors
    assert any(
        e.type == AdcsEventType.CONTROLLABILITY_LOSS and e.severity == Severity.ERROR
        for e in adcs_sol.violations
    )


def test_scan_cycles_optimization_respects_start_time():
    """Verify BUG-OPT-01 fix: scan cycles optimization accounts for maneuver start_time_s."""
    project = Project(
        config=ProjectConfig(duration_s=120.0, calculation_dt_s=0.2),
        maneuvers=[
            HoldManeuver("Initial Hold", duration_s=30.0, roll_deg=-2.0),
            ScanManeuver(
                "Scan",
                start_time_s=30.0,
                duration_s=90.0,
                axis=Axis.ROLL,
                min_angle_deg=-2.0,
                max_angle_deg=2.0,
                period_s=45.0,
                cycles=2.0,
            ),
        ],
    )
    project.adcs.fidelity = AnalysisFidelity.PRELIMINARY_ADCS
    for w in project.adcs.wheels:
        w.max_torque_Nm = 1.0
        w.max_momentum_Nms = 50.0
        w.max_speed_rpm = 10000.0

    scan_m = project.maneuvers[1]
    opt = optimize_project(project, OptimizationObjective.MAXIMIZE_NUMBER_CYCLES, scan_m.id)
    assert opt.feasible
    # Optimized period must fit in remaining duration 90s, not 120s!
    # Period * cycles must equal available duration (90s)
    opt_maneuver = opt.optimized_project.maneuvers[1]
    expected_dur = 120.0 - 30.0
    assert np.isclose(opt_maneuver.cycles * opt_maneuver.period_s, expected_dur, atol=1e-3)


@pytest.mark.gui
def test_gui_v3_components(qtbot):
    """Verify InertiaPanel, WheelPanel sizing, and ProjectSummaryWidget in Qt."""
    from stk_attitude_designer.ui.inertia_panel import InertiaPanel
    from stk_attitude_designer.ui.project_summary import ProjectSummaryWidget
    from stk_attitude_designer.ui.wheel_panel import WheelPanel

    # 1. InertiaPanel
    panel = InertiaPanel()
    qtbot.addWidget(panel)
    panel.mass_spin.setValue(120.0)
    assert panel.geometry().mass_kg == 120.0
    panel.mode_combo.setCurrentIndex(1)  # Mode B: Geometry
    assert panel.value().ixx_kgm2 > 10.0
    panel.copy_estimated_to_manual()
    assert panel.fields["ixx_kgm2"].value() == pytest.approx(panel.value().ixx_kgm2, rel=1e-4)

    # 2. WheelPanel
    w_panel = WheelPanel()
    qtbot.addWidget(w_panel)
    w_panel.load(pyramid_four_wheels())
    assert "YES" in w_panel.controllability_banner.text()
    w_panel.update_sizing_data({
        "rw_sizing": {
            "peak_torque_Nm": 0.05,
            "peak_momentum_Nms": 0.2,
            "peak_speed_rpm": 3000,
        }
    })
    assert "0.0500 N·m" in w_panel.sizing_info.text()
    assert "3600 rpm" in w_panel.sizing_info.text()  # +20% of 3000

    # 3. ProjectSummaryWidget
    summary = ProjectSummaryWidget()
    qtbot.addWidget(summary)
    proj = Project()
    summary.update_project(proj)
    assert "120.0 s" in summary.lbl_mission.text()
    assert "100.0 kg" in summary.lbl_spacecraft.text()
    assert "KINEMATICS ONLY" in summary.lbl_feasibility.text()
