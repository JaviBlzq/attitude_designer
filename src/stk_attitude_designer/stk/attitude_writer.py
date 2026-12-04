"""STK 13 external attitude file writer and validation reader."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Union

import numpy as np
from scipy.spatial.transform import Rotation

from .._compat import compat_zip as zip
from ..domain.project import ProjectConfig
from ..domain.mission import MissionSolution
from ..domain.solution import AttitudeSolution
from ..engine.rotations import unwrap_quaternion_signs
from .frame_adapter import StkFrameAdapter


@dataclass(frozen=True)
class ExportReport:
    path: Path
    sample_count: int
    start_time_s: float
    end_time_s: float
    max_quaternion_norm_error: float
    warning_count: int


def write_attitude_file(
    path: Union[str, Path], config: ProjectConfig, solution: AttitudeSolution
) -> ExportReport:
    """Write an official STK 13 ``AttitudeTimeQuaternions`` ASCII file."""
    solution.validate_arrays()
    if solution.has_errors:
        raise ValueError("Cannot export a solution with validation errors")
    return _write_quaternion_file(
        path,
        config,
        solution.time_s,
        solution.quaternion_stk,
        warning_count=len(solution.warnings),
    )


def write_mission_attitude_file(
    path: Union[str, Path], config: ProjectConfig, solution: MissionSolution
) -> ExportReport:
    """Write the FMC-composed final attitude in the trajectory-owned VVLH frame.

    ``MissionAttitudeSolution.quaternion_xyzw`` represents body-to-VVLH.  STK
    ``AttitudeTimeQuaternions`` records require the inverse transform,
    reference-to-body, while retaining SciPy/STK scalar-last ordering.
    """
    if solution.final_attitude is None:
        raise ValueError(
            "Mission final attitude is unavailable; enable Mission Geometry and recalculate"
        )
    if config.reference_frame.value != "VVLH":
        raise ValueError(
            "Final mission attitude export currently requires the VVLH reference frame"
        )
    attitude = solution.final_attitude
    q = Rotation.from_quat(attitude.quaternion_xyzw).inv().as_quat()
    return _write_quaternion_file(
        path,
        config,
        attitude.time_s,
        q,
        warning_count=len(solution.warnings),
    )


def _write_quaternion_file(
    path: Union[str, Path],
    config: ProjectConfig,
    time_s: np.ndarray,
    quaternions_xyzw: np.ndarray,
    *,
    warning_count: int,
) -> ExportReport:
    """Validate and serialize one STK scalar-last quaternion time history."""
    if config.export_format != "AttitudeTimeQuaternions":
        raise ValueError("Version 1 exports quaternion-only AttitudeTimeQuaternions")
    if config.interpolation_method != "Lagrange":
        raise ValueError("Quaternion-only export uses Lagrange interpolation")
    if not 1 <= config.interpolation_order <= 20:
        raise ValueError("STK interpolation order must be between 1 and 20")
    time = np.asarray(time_s, dtype=float)
    q = unwrap_quaternion_signs(np.asarray(quaternions_xyzw, dtype=float))
    if time.ndim != 1 or q.shape != (len(time), 4) or len(time) < 2:
        raise ValueError("Attitude export requires matching time and quaternion arrays")
    if not np.all(np.isfinite(time)) or not np.all(np.isfinite(q)):
        raise ValueError("Attitude export arrays must be finite")
    if not np.all(np.diff(time) > 0):
        raise ValueError("Attitude times must be strictly increasing")
    norm_error = float(np.max(np.abs(np.linalg.norm(q, axis=1) - 1)))
    if norm_error > 1e-8:
        raise ValueError("Quaternion normalization error exceeds tolerance")
    axes = StkFrameAdapter.coordinate_axes(config)
    lines = [
        "stk.v.13.0",
        "",
        "BEGIN Attitude",
        "",
        f"ScenarioEpoch {config.scenario_epoch_utc}",
        f"CentralBody {config.central_body}",
        f"CoordinateAxes {axes}",
        f"NumberOfAttitudePoints {len(time)}",
        f"InterpolationMethod {config.interpolation_method}",
        f"InterpolationOrder {config.interpolation_order}",
        "",
        "AttitudeTimeQuaternions",
    ]
    lines.extend(
        f"{t:.12f} {a:.16e} {b:.16e} {c:.16e} {d:.16e}"
        for t, (a, b, c, d) in zip(time, q, strict=True)
    )
    lines.extend(["", "END Attitude", ""])
    output = Path(path)
    if output.suffix.lower() != ".a":
        output = output.with_suffix(".a")
    with output.open("w", encoding="ascii", newline="\n") as stream:
        stream.write("\n".join(lines))
    return ExportReport(
        output,
        len(q),
        float(time[0]),
        float(time[-1]),
        norm_error,
        warning_count,
    )


def read_attitude_file(path: Union[str, Path]) -> tuple[dict[str, str], np.ndarray]:
    """Parse the quaternion subset emitted by this application for validation/tests."""
    lines = Path(path).read_text(encoding="ascii").splitlines()
    if not lines or lines[0].strip() != "stk.v.13.0":
        raise ValueError("Not an STK 13 attitude file")
    if "BEGIN Attitude" not in lines or "END Attitude" not in lines:
        raise ValueError("Missing attitude delimiters")
    try:
        data_start = lines.index("AttitudeTimeQuaternions") + 1
    except ValueError as exc:
        raise ValueError("Unsupported attitude data format") from exc
    headers: dict[str, str] = {}
    for line in lines[lines.index("BEGIN Attitude") + 1 : data_start - 1]:
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2:
            headers[parts[0]] = parts[1]
    rows = []
    for line in lines[data_start : lines.index("END Attitude")]:
        if line.strip():
            values = [float(x) for x in line.split()]
            if len(values) != 5:
                raise ValueError("Quaternion row must contain time and four components")
            rows.append(values)
    data = np.asarray(rows, dtype=float)
    if len(data) != int(headers.get("NumberOfAttitudePoints", -1)):
        raise ValueError("Attitude point count mismatch")
    if len(data) < 2 or not np.all(np.diff(data[:, 0]) > 0):
        raise ValueError("Attitude times are not strictly increasing")
    if not np.all(np.isfinite(data)) or not np.allclose(
        np.linalg.norm(data[:, 1:], axis=1), 1, atol=1e-8
    ):
        raise ValueError("Invalid quaternion data")
    return headers, data
