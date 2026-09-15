import json

import numpy as np
import pytest

from stk_attitude_designer.domain.maneuvers import HoldManeuver
from stk_attitude_designer.domain.project import Project, ProjectConfig, ReferenceFrame
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.exporters import load_project, save_project, write_csv
from stk_attitude_designer.stk import read_attitude_file, write_attitude_file


def simple_project(frame=ReferenceFrame.J2000):
    return Project(
        ProjectConfig(
            project_name="test", duration_s=1, calculation_dt_s=0.1, reference_frame=frame
        ),
        maneuvers=[HoldManeuver("hold", duration_s=1, roll_deg=10)],
    )


def test_project_round_trip(tmp_path):
    p = simple_project()
    path = save_project(tmp_path / "case", p)
    assert path.name.endswith(".attproj.json")
    q = load_project(path)
    assert q.to_dict() == p.to_dict()
    json.loads(path.read_text())


def test_csv_columns_and_rows(tmp_path):
    s = generate_solution(simple_project())
    path = write_csv(tmp_path / "out.csv", s)
    lines = path.read_text().splitlines()
    assert len(lines) == len(s.time_s) + 1
    assert "p_jerk_deg_s3" in lines[0]


@pytest.mark.parametrize(
    "frame,axes",
    [
        (ReferenceFrame.J2000, "J2000"),
        (ReferenceFrame.ICRF, "ICRF"),
        (ReferenceFrame.FIXED, "Fixed"),
        (ReferenceFrame.VVLH, "AWB VVLH"),
    ],
)
def test_stk_writer_structure_quaternions_and_frames(tmp_path, frame, axes):
    p = simple_project(frame)
    s = generate_solution(p)
    report = write_attitude_file(tmp_path / "out.a", p.config, s)
    text = report.path.read_text()
    assert text.startswith("stk.v.13.0\n")
    assert "BEGIN Attitude" in text and "END Attitude" in text
    headers, data = read_attitude_file(report.path)
    assert headers["CoordinateAxes"] == axes
    assert int(headers["NumberOfAttitudePoints"]) == len(s.time_s)
    np.testing.assert_allclose(data[:, 0], s.time_s)
    # scalar-last and inverse reference-to-body: +10 degree roll has negative q1
    assert data[0, 1] < 0 and data[0, 4] > 0
    assert report.max_quaternion_norm_error < 1e-12


def test_custom_axes_required_and_newline_rejected(tmp_path):
    p = simple_project(ReferenceFrame.J2000)
    s = generate_solution(p)
    p.config.reference_frame = ReferenceFrame.CUSTOM
    with pytest.raises(ValueError):
        write_attitude_file(tmp_path / "bad.a", p.config, s)
    p.config.custom_stk_axes = "AWB Axes Satellite/Sat\nOops"
    with pytest.raises(ValueError):
        write_attitude_file(tmp_path / "bad.a", p.config, s)


def test_v1_project_backward_compatibility(tmp_path):
    from stk_attitude_designer.domain.maneuvers import (
        DefineBy,
        InitialPosition,
        RepeatMode,
        ScanManeuver,
    )

    v1_json = {
        "format": "stk-attitude-designer-project",
        "version": 1,
        "config": {
            "project_name": "Legacy V1 Mission",
            "scenario_epoch_utc": "1 Jan 2026 00:00:00.000",
            "duration_s": 60.0,
            "calculation_dt_s": 0.1,
            "central_body": "Earth",
            "reference_frame": "VVLH",
            "ypr_sequence": "321",
            "preview_fps": 30,
            "export_format": "AttitudeTimeQuaternions",
            "custom_stk_axes": "",
            "interpolation_method": "Lagrange",
            "interpolation_order": 1,
            "boresight_axis": "+Z",
        },
        "maneuvers": [
            {
                "type": "scan",
                "name": "Legacy Scan",
                "start_time_s": 0.0,
                "axis": "Roll",
                "min_angle_deg": -15.0,
                "max_angle_deg": 15.0,
                "duration_s": 60.0,
                "cycles": 3.0,
                "profile": "triangle",
                "timing_mode": "duration",
                "period_s": 20.0,
                "max_rate_deg_s": 1.5,
                "max_accel_deg_s2": 0.2,
                "max_jerk_deg_s3": 0.1,
                "dwell_at_min_s": 0.0,
                "dwell_at_max_s": 0.0,
                "initial_direction": 1,
                "phase_deg": -90.0,
            }
        ],
        "limits": {
            "max_abs_roll_deg": {"enabled": False, "value": 180.0},
            "max_abs_pitch_deg": {"enabled": False, "value": 90.0},
            "max_abs_yaw_deg": {"enabled": False, "value": 180.0},
            "max_body_rate_deg_s": {"enabled": True, "value": 5.0},
            "max_body_accel_deg_s2": {"enabled": True, "value": 1.0},
            "max_body_jerk_deg_s3": {"enabled": False, "value": 1.0},
        },
        "model_path": "",
        "model_alignment_ypr_deg": [0.0, 0.0, 0.0],
    }
    file_path = tmp_path / "legacy_v1.attproj.json"
    file_path.write_text(json.dumps(v1_json))

    loaded_proj = load_project(file_path)
    assert loaded_proj.to_dict()["version"] == 4
    assert len(loaded_proj.maneuvers) == 1
    m = loaded_proj.maneuvers[0]
    assert isinstance(m, ScanManeuver)
    assert m.name == "Legacy Scan"
    assert m.min_angle_deg == -15.0
    assert m.max_angle_deg == 15.0
    # Defaults must be properly assigned
    assert m.repeat_mode == RepeatMode.CYCLES
    assert m.define_by == DefineBy.PERIOD
    assert m.initial_position == InitialPosition.MINIMUM

    sol = generate_solution(loaded_proj)
    assert not sol.has_errors
    assert len(sol.time_s) > 0
