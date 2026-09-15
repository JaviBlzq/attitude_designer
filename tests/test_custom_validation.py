import numpy as np

from stk_attitude_designer.domain.maneuvers import (
    CustomManeuver,
    ProfileKind,
    SlewManeuver,
    TimingMode,
)
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.domain.solution import Severity
from stk_attitude_designer.engine import generate_solution


def test_custom_csv_optional_columns_resamples_and_persists(tmp_path):
    path = tmp_path / "custom.csv"
    path.write_text("time_s,roll_deg\n0,0\n1,10\n2,0\n", encoding="utf-8")
    maneuver = CustomManeuver("custom", csv_path=str(path), duration_s=2, axes=["Roll"])
    solution = generate_solution(
        Project(ProjectConfig(duration_s=4, calculation_dt_s=0.25), maneuvers=[maneuver])
    )
    assert solution.roll_deg[np.searchsorted(solution.time_s, 1)] == 10
    np.testing.assert_allclose(solution.roll_deg[solution.time_s >= 2], 0)
    np.testing.assert_allclose(solution.pitch_deg, 0)


def test_synchronized_multiaxis_slew_finishes_together_and_holds_target():
    maneuver = SlewManeuver(
        "combined",
        target_roll_deg=3,
        target_pitch_deg=20,
        axes=["Roll", "Pitch"],
        profile=ProfileKind.S_CURVE,
        synchronized_axes=True,
    )
    solution = generate_solution(
        Project(ProjectConfig(duration_s=40, calculation_dt_s=0.1), maneuvers=[maneuver])
    )
    end = next(event.time_s for event in solution.events if event.message == "End combined")
    index = np.where(np.isclose(solution.time_s, end))[0][0]
    np.testing.assert_allclose(
        [solution.roll_deg[index], solution.pitch_deg[index]], [3, 20], atol=1e-9
    )
    np.testing.assert_allclose(solution.ypr_rate_deg_s[index, :2], 0, atol=1e-8)
    np.testing.assert_allclose(solution.roll_deg[index:], 3, atol=1e-9)
    np.testing.assert_allclose(solution.pitch_deg[index:], 20, atol=1e-9)


def test_enabled_angle_limit_is_nonblocking_warning():
    project = Project(
        ProjectConfig(duration_s=2, calculation_dt_s=0.1),
        maneuvers=[],
    )
    project.limits.max_abs_roll_deg.enabled = True
    project.limits.max_abs_roll_deg.value = 1
    project.maneuvers.append(
        SlewManeuver(
            "limit",
            target_roll_deg=5,
            axes=["Roll"],
            profile=ProfileKind.QUINTIC,
            timing_mode=TimingMode.DURATION,
            duration_s=1,
        )
    )
    solution = generate_solution(project)
    assert not solution.has_errors
    assert any(
        item.severity == Severity.WARNING and item.quantity == "|Roll|"
        for item in solution.constraint_violations
    )
