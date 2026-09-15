"""Versioned project JSON persistence."""

import json
import logging
import os
import tempfile
from math import isfinite
from pathlib import Path
from typing import Union

from ..domain.project import Project

logger = logging.getLogger(__name__)


def save_project(path: Union[str, Path], project: Project) -> Path:
    output = Path(path)
    if not output.name.lower().endswith(".attproj.json"):
        output = output.with_name(output.name + ".attproj.json")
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
    project.config.validate()
    project.adcs.geometry.validate()
    project.adcs.inertia.matrix()
    return project
