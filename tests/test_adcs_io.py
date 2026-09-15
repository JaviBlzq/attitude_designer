import csv
import json

from stk_attitude_designer.adcs.analysis import analyze_adcs
from stk_attitude_designer.adcs.wheel_config import import_wheel_models
from stk_attitude_designer.domain.maneuvers import HoldManeuver
from stk_attitude_designer.domain.project import Project, ProjectConfig
from stk_attitude_designer.engine.timeline import generate_solution
from stk_attitude_designer.exporters import (
    write_adcs_csv,
    write_adcs_summary_json,
    write_engineering_summary,
)


def test_adcs_csv_json_and_markdown_exports(tmp_path):
    project = Project(
        ProjectConfig(duration_s=2, calculation_dt_s=1),
        maneuvers=[HoldManeuver("hold", duration_s=2)],
    )
    attitude = generate_solution(project)
    adcs = analyze_adcs(attitude, project.adcs)

    csv_path = write_adcs_csv(tmp_path / "adcs.csv", adcs)
    with csv_path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    assert len(rows) == len(attitude.time_s) + 1
    assert "RW-1_speed_rpm" in rows[0]
    assert "payload_usable" in rows[0]

    json_path = write_adcs_summary_json(tmp_path / "summary.json", adcs)
    summary = json.loads(json_path.read_text(encoding="utf-8"))
    assert summary["analysis"] == "Preliminary ADCS"
    assert summary["summary_metrics"]["allocation_rank"] == 3

    report_path = write_engineering_summary(tmp_path / "report.md", project, attitude, adcs)
    report = report_path.read_text(encoding="utf-8")
    assert "Peak required torque" in report
    assert "Payload usable" in report


def test_wheel_library_csv_and_json_import(tmp_path):
    record = {
        "name": "Custom",
        "wheel_inertia_kgm2": 0.001,
        "max_torque_Nm": 0.1,
        "max_momentum_Nms": 2,
        "max_speed_rpm": 5000,
    }
    json_path = tmp_path / "wheels.json"
    json_path.write_text(json.dumps([record]), encoding="utf-8")
    assert import_wheel_models(json_path) == [record]

    csv_path = tmp_path / "wheels.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=record)
        writer.writeheader()
        writer.writerow(record)
    imported = import_wheel_models(csv_path)
    assert imported[0]["name"] == "Custom"
    assert imported[0]["max_speed_rpm"] == 5000
