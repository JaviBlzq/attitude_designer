"""Independent adversarial regressions: behavior, not registry counts."""

import os
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QFileDialog, QMessageBox

from stk_attitude_designer.domain.maneuvers import (
    CustomManeuver,
    DefineBy,
    HoldManeuver,
    InitialPosition,
    ProfileKind,
    RepeatMode,
    ScanManeuver,
    SlewManeuver,
    TimingMode,
)
from stk_attitude_designer.domain.project import ProgramMode, Project, ProjectConfig
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.ui.main_window import MainWindow
from stk_attitude_designer.ui.solution_state import SolutionState


def program(*segments, duration=40):
    return Project(
        ProjectConfig(duration_s=duration, calculation_dt_s=0.1),
        maneuvers=list(segments),
        program_mode=ProgramMode.SEQUENTIAL,
    )


def scan(duration=5, start=0, profile=ProfileKind.S_CURVE):
    return ScanManeuver(
        "scan",
        start_time_s=start,
        duration_s=duration,
        min_angle_deg=0,
        max_angle_deg=20,
        profile=profile,
        define_by=DefineBy.CONSTRAINTS,
        repeat_mode=RepeatMode.DURATION,
        max_rate_deg_s=2,
        max_accel_deg_s2=1,
        max_jerk_deg_s3=1,
    )


@pytest.mark.parametrize("cut", [0.5, 5.0])
def test_truncated_scurve_cannot_hide_stop_at_adjacent_hold(cut):
    result = generate_solution(program(scan(cut), HoldManeuver("hold", cut, duration_s=10)))
    assert result.has_errors, "A nonzero-rate cut must not masquerade as rest-to-rest"


def test_nonzero_rate_scan_end_before_gap_is_rejected():
    result = generate_solution(program(scan(5)))
    assert result.has_errors


def test_hold_to_center_start_scan_reports_velocity_jump():
    m = scan(10, 5, ProfileKind.SINUSOIDAL)
    m.min_angle_deg, m.max_angle_deg = -5, 5
    m.initial_position = InitialPosition.CENTER
    result = generate_solution(program(HoldManeuver("hold", duration_s=5), m))
    assert result.has_errors


def test_csv_truncated_value_does_not_jump_to_last_file_row(tmp_path):
    path = tmp_path / "ramp.csv"
    path.write_text("time_s,roll_deg\n0,0\n10,10\n", encoding="utf-8")
    result = generate_solution(
        program(CustomManeuver("CSV", csv_path=str(path), duration_s=5, axes=["Roll"]))
    )
    assert np.allclose(result.roll_deg[result.time_s > 5], 5)
    assert result.has_errors  # nonzero-rate truncation must be diagnosed


def test_current_array_validation_rejects_invalid_quaternion_and_time():
    solution = generate_solution(program(HoldManeuver("hold", duration_s=40)))
    q = solution.quaternion_stk.copy()
    q[3] *= 2
    with pytest.raises(ValueError):
        replace(solution, quaternion_stk=q).validate_arrays()
    t = solution.time_s.copy()
    t[-1] = np.inf
    with pytest.raises(ValueError):
        replace(solution, time_s=t).validate_arrays()


@pytest.fixture
def window(qtbot, monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: QMessageBox.StandardButton.Ok)
    w = MainWindow()
    qtbot.addWidget(w)
    w.schedule_regeneration()
    qtbot.waitUntil(lambda: w.solution_state == SolutionState.CURRENT, timeout=5000)
    return w


def test_recalculate_cannot_bypass_invalid_form(window, qtbot):
    window.adcs_panel.wheels.table.item(0, 4).setText("invalid")
    assert window.solution_state == SolutionState.ERROR
    window.schedule_regeneration()
    qtbot.wait(450)
    assert window.solution_state == SolutionState.ERROR
    assert not window._is_current_solution()


@pytest.mark.parametrize("kind", ["optimization", "monte_carlo"])
def test_late_study_rejected_after_edit(window, monkeypatch, kind):
    request = window._study_ids[kind]
    window._study_revisions[kind] = window._project_revision
    panel = getattr(window.adcs_panel, kind)
    delivered = []
    monkeypatch.setattr(panel, "set_result", delivered.append)
    window.mission.duration.setValue(121)
    window._study_complete(kind, request, object(), "")
    assert not delivered
    assert getattr(window, kind + "_result") is None


def test_export_rechecks_after_dialog_nested_event_loop(window, monkeypatch, tmp_path):
    dest = tmp_path / "stale.csv"

    def choose(*args):
        window.mission.duration.setValue(121)
        return str(dest), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    window.export_csv()
    assert not dest.exists()


def test_failed_save_as_does_not_throw_or_clear_dirty(window, monkeypatch, tmp_path):
    window.mission.duration.setValue(121)
    dest = tmp_path / "absent" / "design.attproj.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(dest), ""))
    assert window.save_as() is False
    assert window._dirty


def test_mode_switch_preserves_invalid_scan_draft(window):
    m = scan(40)
    window.project.maneuvers[:] = [m]
    window.load_into_ui()
    before = deepcopy(window.project.to_dict())
    for index in [1, 0, 1, 0]:
        window.mode_tabs.setCurrentIndex(index)
    after = window.project.to_dict()
    before["adcs"]["advanced_mode"] = after["adcs"]["advanced_mode"]
    assert before == after


def test_infeasible_optimization_not_applied(window):
    original = window.project
    window._study_revisions["optimization"] = window._project_revision
    window.optimization_result = SimpleNamespace(feasible=False, optimized_project=Project())
    window.apply_optimization()
    assert window.project is original


@pytest.mark.parametrize(
    "profile", [ProfileKind.QUINTIC, ProfileKind.S_CURVE, ProfileKind.BANG_BANG]
)
def test_period_controls_first_and_subsequent_scan_legs(profile):
    from stk_attitude_designer.engine.timeline import _scan_sample

    m = scan(80, profile=profile)
    m.define_by, m.period_s = DefineBy.PERIOD, 80
    sample, *_ = _scan_sample(m, np.array([0.0, 20.0, 40.0, 60.0, 80.0]), 80)
    assert sample.angle_deg == pytest.approx([0, 10, 20, 10, 0], abs=1e-8)


def test_unrelated_form_edit_preserves_hidden_high_precision_values(window):
    window.project.adcs.inertia.ixx_kgm2 = 18.123456789123
    window.project.adcs.geometry.bus_x_m = 0.812345678912
    window.load_into_ui()
    window.mission.name.setText("Precision preserved")
    assert window.project.adcs.inertia.ixx_kgm2 == 18.123456789123
    assert window.project.adcs.geometry.bus_x_m == 0.812345678912


def test_invalid_form_is_transactional(window):
    before = deepcopy(window.project.to_dict())
    window.adcs_panel.wheels.table.item(0, 4).setText("invalid")
    window.mission.name.setText("Not yet committed")
    assert window.project.to_dict() == before


def test_atomic_save_failure_keeps_previous_file(tmp_path, monkeypatch):
    from stk_attitude_designer.exporters import project_serializer as serializer

    target = serializer.save_project(tmp_path / "project", Project())
    before = target.read_bytes()

    def fail(*args):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(serializer.os, "replace", fail)
    with pytest.raises(OSError):
        serializer.save_project(target, program(scan()))
    assert target.read_bytes() == before
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("runs", [10, 100])
@pytest.mark.parametrize("distribution", ["normal", "uniform", "fixed"])
def test_monte_carlo_effective_geometry_uncertainty_and_seed(runs, distribution):
    from stk_attitude_designer.adcs.config import AnalysisFidelity
    from stk_attitude_designer.adcs.inertia import InertiaMode
    from stk_attitude_designer.adcs.monte_carlo import (
        DistributionSpec,
        DistributionType,
        MonteCarloConfig,
        run_monte_carlo,
    )

    p = program(
        SlewManeuver(
            "slew",
            duration_s=10,
            target_roll_deg=10,
            profile=ProfileKind.QUINTIC,
            timing_mode=TimingMode.DURATION,
        ),
        duration=10,
    )
    p.adcs.fidelity = AnalysisFidelity.PRELIMINARY_ADCS
    p.adcs.inertia_mode = InertiaMode.GEOMETRY
    solution = generate_solution(p)
    cfg = MonteCarloConfig(runs, 55, {"Ixx": DistributionSpec(DistributionType(distribution), 0.1)})
    a = run_monte_carlo(solution, p.adcs, cfg)
    b = run_monte_carlo(solution, p.adcs, cfg)
    assert a.classifications == b.classifications
    for key in a.metrics:
        np.testing.assert_array_equal(a.metrics[key], b.metrics[key])
        assert a.statistics[key]["p5"] <= a.statistics[key]["p50"] <= a.statistics[key]["p95"]
    assert a.pass_fraction + a.warning_fraction + a.failure_fraction == pytest.approx(1)
    assert p.adcs.inertia_mode == InertiaMode.GEOMETRY
    if distribution != "fixed":
        assert np.ptp(a.metrics["peak_body_torque_Nm"]) > 0


def test_help_ids_match_catalog_semantics(window):
    from stk_attitude_designer.ui.parameter_help import ParameterHelpRegistry

    assert window.mission.axes.property("field_id") == "EX01"
    assert window.mission.order.property("field_id") == "EX03"
    for i, (distribution, spread) in enumerate(
        window.adcs_panel.monte_carlo.distributions.values(), 6
    ):
        assert spread.property("field_id") == f"MC{i:02}"
        assert distribution.toolTip() and spread.accessibleDescription()
    assert "half-width" in ParameterHelpRegistry.get("MC06").short


def test_missing_model_returns_actionable_fallback(tmp_path):
    from stk_attitude_designer.viewer.model_loader import load_model

    mesh, warning = load_model(str(tmp_path / "missing.stl"))
    assert mesh.n_points > 0
    assert "missing" in warning.lower()


def test_partial_scenario_cut_retains_actual_endpoint_rate():
    result = generate_solution(program(scan(5), duration=5))
    assert result.body_rate_deg_s[-1, 0] == pytest.approx(2)


def test_bangbang_slew_honors_requested_duration():
    m = SlewManeuver(
        "bang",
        target_roll_deg=10,
        profile=ProfileKind.BANG_BANG,
        timing_mode=TimingMode.DURATION,
        duration_s=20,
        max_accel_deg_s2=1,
    )
    result = generate_solution(program(m, duration=25))
    assert result.roll_deg[np.searchsorted(result.time_s, 10)] == pytest.approx(5)
    assert result.resolved_segments[0].end_s == 20


@pytest.mark.parametrize("operation", ["new", "open", "close"])
@pytest.mark.parametrize("answer", ["Save", "Discard", "Cancel"])
def test_dirty_guard_matrix(window, monkeypatch, tmp_path, operation, answer):
    from PySide6.QtGui import QCloseEvent

    from stk_attitude_designer.exporters.project_serializer import save_project

    window._dirty = True
    original = window.project
    target = save_project(tmp_path / "incoming", program(HoldManeuver("incoming")))
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: getattr(QMessageBox.StandardButton, answer)
    )
    saves = []
    monkeypatch.setattr(window, "save", lambda: saves.append(True) or True)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(target), ""))
    monkeypatch.delenv("QT_QPA_PLATFORM", raising=False)
    if operation == "new":
        window.new_project()
    elif operation == "open":
        window.open_project()
    else:
        event = QCloseEvent()
        window.closeEvent(event)
        assert event.isAccepted() == (answer != "Cancel")
    if operation != "close":
        assert (window.project is original) == (answer == "Cancel")
    assert bool(saves) == (answer == "Save")
    window._dirty = False


@pytest.mark.parametrize(
    "objective_name", ["MINIMIZE_SLEW_TIME", "MAXIMIZE_SCAN_RATE", "MAXIMIZE_NUMBER_CYCLES"]
)
def test_all_optimization_objectives_respect_kinematic_margin(objective_name):
    from stk_attitude_designer.adcs.inertia import SpacecraftInertia
    from stk_attitude_designer.adcs.optimization import (
        OptimizationObjective,
        _evaluate,
        optimize_project,
    )

    m = (
        SlewManeuver(
            "slew",
            target_roll_deg=3,
            profile=ProfileKind.QUINTIC,
            timing_mode=TimingMode.DURATION,
            duration_s=10,
        )
        if objective_name == "MINIMIZE_SLEW_TIME"
        else ScanManeuver("scan", min_angle_deg=-3, max_angle_deg=3, period_s=20, max_rate_deg_s=1)
    )
    p = program(m, duration=20)
    p.adcs.inertia = SpacecraftInertia(1, 1, 1)
    for wheel in p.adcs.wheels:
        wheel.max_torque_Nm, wheel.max_momentum_Nms, wheel.max_speed_rpm = 10, 100, 1e8
    p.limits.max_body_rate_deg_s.value = 1
    result = optimize_project(p, getattr(OptimizationObjective, objective_name))
    assert result.feasible and result.margin_fraction >= -1e-10
    assert _evaluate(result.optimized_project)[0]
    assert result.limiting_constraint
    infeasible = deepcopy(p)
    infeasible.limits.max_abs_roll_deg.enabled = True
    infeasible.limits.max_abs_roll_deg.value = 0.01
    assert not _evaluate(infeasible)[0]


@pytest.mark.parametrize(
    "profile", [ProfileKind.QUINTIC, ProfileKind.S_CURVE, ProfileKind.BANG_BANG]
)
def test_fractional_cycles_are_time_fraction_not_rounded_legs(profile):
    from stk_attitude_designer.engine.timeline import _scan_sample

    m = scan(profile=profile)
    m.define_by, m.period_s, m.repeat_mode, m.cycles = DefineBy.PERIOD, 80, RepeatMode.CYCLES, 0.25
    sample, duration, *_ = _scan_sample(m, np.array([20.0, 21.0]), 80)
    assert duration == 20
    assert sample.angle_deg == pytest.approx([10, 10])


def test_packaged_help_catalog_matches_source_and_works_without_docs(monkeypatch):
    from stk_attitude_designer.ui import parameter_help as help_module

    expected = help_module._catalog_records()
    monkeypatch.setattr(help_module.Path, "is_file", lambda path: False)
    actual = help_module._catalog_records()
    assert {key: record.short for key, record in actual.items()} == {
        key: record.short for key, record in expected.items()
    }
    assert actual["VI20"].short and actual["IN04"].short


def test_display_alignment_does_not_rotate_physical_axes():
    from scipy.spatial.transform import Rotation

    from stk_attitude_designer.viewer.viewer3d import AttitudeViewer

    actor, body, wheel = SimpleNamespace(), SimpleNamespace(), SimpleNamespace()
    rotation = Rotation.from_euler("x", 25, degrees=True)
    alignment = Rotation.from_euler("z", 90, degrees=True)
    fake = SimpleNamespace(
        _actor=actor,
        _body_axes=[body],
        _wheel_axes=[wheel],
        _vvlh_axes=[],
        _boresight_actor=None,
        _nadir_actor=None,
        vector_scale=1,
        _cached_alignment=lambda: alignment,
        _scaled_matrix=lambda r, scale=1: r.as_matrix() * scale,
    )
    AttitudeViewer._update_actor_transforms(fake, rotation)
    np.testing.assert_allclose(body.user_matrix, rotation.as_matrix())
    np.testing.assert_allclose(wheel.user_matrix, rotation.as_matrix())
    assert not np.allclose(actor.user_matrix, body.user_matrix)


@pytest.mark.parametrize("axis", ["+X", "-X", "+Y", "-Y", "+Z", "-Z"])
def test_payload_mesh_respects_signed_geometry_axis(axis):
    from stk_attitude_designer.adcs.inertia import SpacecraftGeometry
    from stk_attitude_designer.viewer.model_loader import build_newspace_spacecraft

    geometry = SpacecraftGeometry(payload_boresight_axis=axis, payload_baffle_length_m=3)
    mesh = build_newspace_spacecraft(geometry)
    index = "XYZ".index(axis[-1])
    extent = mesh.bounds[2 * index + (axis[0] == "+")]
    assert abs(extent) >= 3


@pytest.mark.parametrize('csv_text', [
    'time_s,roll_deg\n0,0\n,1\n', 'time_s,roll_deg\n0,0\n1,nan\n',
    'time_s,roll_deg\n0,0\n0,1\n', 'time_s,pitch_deg\n0,0\n1,1\n',
])
def test_malformed_csv_errors_are_actionable(tmp_path, csv_text):
    path = tmp_path / 'invalid.csv'
    path.write_text(csv_text, encoding='utf-8')
    with pytest.raises(ValueError, match='CSV'):
        generate_solution(program(CustomManeuver('import', csv_path=str(path), axes=['Roll'])))


def test_invalid_project_load_keeps_current_document(window, tmp_path):
    path = tmp_path / 'bad.attproj.json'
    path.write_text('{invalid', encoding='utf-8')
    original = deepcopy(window.project.to_dict())
    window._load_path(path)
    assert window.project.to_dict() == original


@pytest.mark.parametrize('value', [float('nan'), float('inf')])
def test_nonfinite_wheel_capability_is_rejected(value):
    from stk_attitude_designer.adcs.wheel import ReactionWheel
    with pytest.raises(ValueError, match='finite'):
        ReactionWheel('bad', [1, 0, 0], max_torque_Nm=value)
