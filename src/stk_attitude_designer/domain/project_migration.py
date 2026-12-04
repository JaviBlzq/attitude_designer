"""Deterministic migration of native project dictionaries to schema v4."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Tuple


PROJECT_FORMAT = "stk-attitude-designer-project"
CURRENT_PROJECT_VERSION = 4
CURRENT_SCHEMA_VERSION = "4.0.0"


def project_source_version(data: dict[str, Any]) -> int:
    """Return the native major version without modifying the input dictionary."""
    if data.get("format") != PROJECT_FORMAT:
        raise ValueError("Unsupported project format")
    raw_version = data.get("version")
    if raw_version is None:
        raw_version = str(data.get("schema_version", "1.0.0")).split(".", 1)[0]
    try:
        version = int(raw_version)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid project schema version: {raw_version!r}") from exc
    if version < 1 or version > CURRENT_PROJECT_VERSION:
        raise ValueError(f"Unsupported project version: {version}")
    return version


def migrate_project_dict(data: dict[str, Any]) -> Tuple[dict[str, Any], int]:
    """Return a v4 copy plus the source major version.

    Legacy projects deliberately receive no synthetic orbit, sensor, or FMC
    configuration.  Mission geometry is explicitly disabled, so their original
    attitude-only behavior remains authoritative until the user opts in.
    """
    if not isinstance(data, dict):
        raise TypeError("Project root must be a dictionary")
    source_version = project_source_version(data)
    migrated = deepcopy(data)
    migrated["format"] = PROJECT_FORMAT
    migrated["version"] = CURRENT_PROJECT_VERSION
    migrated["schema_version"] = CURRENT_SCHEMA_VERSION
    migrated.setdefault("mission_geometry", {"enabled": False})
    return migrated, source_version
