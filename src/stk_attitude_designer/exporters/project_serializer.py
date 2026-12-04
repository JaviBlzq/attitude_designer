"""Versioned project JSON persistence."""

import json
import logging
import os
import tempfile
from math import isfinite
from pathlib import Path
from typing import Union

from ..domain.maneuvers import CustomManeuver
from ..domain.project import Project

logger = logging.getLogger(__name__)


def save_project(path: Union[str, Path], project: Project) -> Path:
    output = Path(path)
    if not output.name.lower().endswith(".attproj.json"):
        output = output.with_name(output.name + ".attproj.json")
    _capture_external_csv_metadata(project)
    content = json.dumps(project.to_dict(), indent=2, allow_nan=False) + "\n"
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=output.parent, suffix=".tmp", delete=False
        ) as stream:
            temporary = stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, output)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
    return output


def load_project(path: Union[str, Path]) -> Project:
    def reject_constant(value):
        raise ValueError(f"Project contains non-finite number: {value}")

    data = json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=reject_constant)
    if not isinstance(data, dict):
        raise TypeError("Project root must be a JSON object")

    def validate_numbers(value):
        if isinstance(value, float) and not isfinite(value):
            raise ValueError("Project contains a non-finite number")
        if isinstance(value, dict):
            for item in value.values():
                validate_numbers(item)
        elif isinstance(value, list):
            for item in value:
                validate_numbers(item)

    validate_numbers(data)
    project = Project.from_dict(data)
    project.external_input_warnings.extend(_external_csv_warnings(project))
    project.config.validate()
    project.adcs.geometry.validate()
    project.adcs.inertia.matrix()
    return project


def _capture_external_csv_metadata(project: Project) -> None:
    """Persist the lightweight v4.0 integrity baseline for Custom CSV inputs."""
    for maneuver in project.maneuvers:
        if not isinstance(maneuver, CustomManeuver) or not maneuver.csv_path:
            continue
        try:
            stat = Path(maneuver.csv_path).stat()
        except OSError:
            # Preserve the last known baseline so deletion remains detectable.
            continue
        maneuver.csv_mtime_ns = stat.st_mtime_ns
        maneuver.csv_size_bytes = stat.st_size


def _external_csv_warnings(project: Project) -> list[str]:
    """Report changed/missing CSV dependencies without claiming content hashing."""
    warnings = []
    for maneuver in project.maneuvers:
        if not isinstance(maneuver, CustomManeuver) or not maneuver.csv_path:
            continue
        if maneuver.csv_mtime_ns is None or maneuver.csv_size_bytes is None:
            continue
        path = Path(maneuver.csv_path)
        try:
            stat = path.stat()
        except OSError:
            warnings.append(
                f"External CSV for '{maneuver.name}' is missing or inaccessible: {path}"
            )
            continue
        if (
            stat.st_mtime_ns != maneuver.csv_mtime_ns
            or stat.st_size != maneuver.csv_size_bytes
        ):
            warnings.append(
                f"External CSV for '{maneuver.name}' may have changed since the project "
                f"was saved: {path}"
            )
    return warnings
