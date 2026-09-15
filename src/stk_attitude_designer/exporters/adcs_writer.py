"""Preliminary-ADCS CSV, JSON summary, and engineering report exports."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any, Optional, Union

import numpy as np

from ..adcs.solution import AdcsSolution
from ..domain.project import Project
from ..domain.solution import AttitudeSolution

logger = logging.getLogger(__name__)


def _json_value(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value


def write_adcs_csv(path: Union[str, Path], solution: AdcsSolution) -> Path:
    solution.validate_arrays()
    output = Path(path)
    axes = ("x", "y", "z")
    headers = ["time_s"]
    headers += [f"body_torque_{axis}_Nm" for axis in axes]
    headers += [f"disturbance_torque_{axis}_Nm" for axis in axes]
    headers += [f"total_required_torque_{axis}_Nm" for axis in axes]
    for name in solution.wheel_names:
        safe = name.replace(" ", "_")
        headers += [
            f"{safe}_torque_Nm",
            f"{safe}_speed_rpm",
            f"{safe}_momentum_Nms",
            f"{safe}_torque_margin",
            f"{safe}_speed_margin",
            f"{safe}_momentum_margin",
        ]
    headers += [
        "payload_stable",
        "payload_usable",
        "exposure_start_valid",
        "jitter_arcsec",
        "off_nadir_deg",
        "total_power_W",
        "desaturation_active",
    ]
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        for i, time in enumerate(solution.time_s):
            row: list[Any] = [
                time,
                *solution.body_torque_required_Nm[i],
                *solution.disturbance_torque_Nm[i],
                *solution.total_required_torque_Nm[i],
            ]
            for j in range(len(solution.wheel_names)):
                row += [
                    solution.wheel_torque_Nm[i, j],
                    solution.wheel_speed_rpm[i, j],
                    solution.wheel_momentum_Nms[i, j],
                    solution.torque_margin[i, j],
                    solution.speed_margin[i, j],
                    solution.momentum_margin[i, j],
                ]
            row += [
                solution.payload_stable[i],
                solution.payload_usable[i],
                solution.exposure_start_valid[i],
                solution.jitter_arcsec[i],
                solution.off_nadir_deg[i],
                solution.total_power_W[i],
                solution.desaturation_active[i],
            ]
            writer.writerow(row)
    return output


def write_adcs_summary_json(path: Union[str, Path], solution: AdcsSolution) -> Path:
    output = Path(path)
    data = {
        "analysis": "Preliminary ADCS",
        "summary_metrics": _json_value(solution.summary_metrics),
        "events": [
            {
                "type": event.type.value,
                "time_s": event.time_s,
                "severity": event.severity.value,
                "message": event.message,
                "wheel": event.wheel,
                "value": event.value,
                "limit": event.limit,
            }
            for event in solution.events
        ],
    }
    output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return output


def write_engineering_summary(
    path: Union[str, Path],
    project: Project,
    attitude: AttitudeSolution,
    adcs: AdcsSolution,
    monte_carlo: Optional[Any] = None,
) -> Path:
    output = Path(path)
    m = adcs.summary_metrics
    inertia = project.adcs.inertia
    lines = [
        f"# Engineering Summary — {project.config.project_name}",
        "",
        "> Preliminary rigid-body and actuator feasibility analysis; not flight qualification.",
        "",
        "## Mission",
        "",
        f"- Duration: {project.config.duration_s:g} s",
        f"- Calculation step: {project.config.calculation_dt_s:g} s",
        f"- Reference frame: {project.config.reference_frame.value}",
        f"- Maneuvers: {len(project.maneuvers)}",
        "",
        "## Spacecraft and actuators",
        "",
        (
            f"- Inertia diagonal: [{inertia.ixx_kgm2:g}, {inertia.iyy_kgm2:g}, "
            f"{inertia.izz_kgm2:g}] kg·m²"
        ),
        f"- Wheels: {m['enabled_wheel_count']} enabled / {m['wheel_count']} configured",
        (
            f"- Allocation rank / condition: {m['allocation_rank']} / "
            f"{float(m['allocation_condition_number']):.4g}"
        ),
        "",
        "## Peaks and margins",
        "",
        f"- Peak body rate: {float(m['peak_body_rate_deg_s']):.6g} deg/s",
        f"- Peak body acceleration: {float(m['peak_body_accel_deg_s2']):.6g} deg/s²",
        f"- Peak required torque: {float(m['peak_body_torque_Nm']):.6g} N·m",
        f"- Peak wheel torque: {float(m['peak_wheel_torque_Nm']):.6g} N·m",
        f"- Peak wheel speed: {float(m['peak_wheel_speed_rpm']):.6g} rpm",
        f"- Peak wheel momentum: {float(m['peak_wheel_momentum_Nms']):.6g} N·m·s",
        (
            f"- Minimum torque / speed / momentum margins: "
            f"{float(m['minimum_torque_margin_fraction']):.2%} / "
            f"{float(m['minimum_speed_margin_fraction']):.2%} / "
            f"{float(m['minimum_momentum_margin_fraction']):.2%}"
        ),
        "",
        "## Payload and power",
        "",
        f"- Payload usable: {float(m['payload_usable_fraction']):.2%}",
        f"- Usable windows: {m['payload_window_count']}",
        f"- Valid exposure windows: {m['valid_exposure_window_count']}",
        (
            f"- Average / peak power: {float(m['average_power_W']):.3g} / "
            f"{float(m['peak_power_W']):.3g} W"
        ),
        f"- Energy: {float(m['energy_Wh']):.4g} Wh",
        "",
        "## Findings",
        "",
    ]
    lines.extend(f"- {warning}" for warning in adcs.warnings)
    if not adcs.warnings:
        lines.append("- No actuator warnings.")
    if monte_carlo is not None:
        lines.extend(
            [
                "",
                "## Monte Carlo",
                "",
                (
                    f"- PASS / WARNING / FAIL: {monte_carlo.pass_fraction:.2%} / "
                    f"{monte_carlo.warning_fraction:.2%} / "
                    f"{monte_carlo.failure_fraction:.2%}"
                ),
                f"- Seed: {monte_carlo.seed}",
            ]
        )
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output
