"""Documented reaction-wheel configuration presets and metrics."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Union

import numpy as np

from .wheel import GENERIC_WHEEL_LIBRARY, ReactionWheel


def orthogonal_three_wheels(model: str = "Generic Medium Wheel") -> list[ReactionWheel]:
    spec = GENERIC_WHEEL_LIBRARY[model]
    return [
        ReactionWheel("RW-X", [1, 0, 0], **spec),
        ReactionWheel("RW-Y", [0, 1, 0], **spec),
        ReactionWheel("RW-Z", [0, 0, 1], **spec),
    ]


def pyramid_four_wheels(
    cant_angle_deg: float = 54.735610317,
    model: str = "Generic Medium Wheel",
) -> list[ReactionWheel]:
    """Return four wheels at 90° azimuth spacing, canted from body +Z.

    The default arccos(1/sqrt(3)) cant gives axes proportional to
    ``[±1, ±1, 1]``: a conventional symmetric four-wheel pyramid.
    """
    if not 1 <= cant_angle_deg <= 89:
        raise ValueError("Pyramid cant angle must be between 1 and 89 degrees")
    spec = GENERIC_WHEEL_LIBRARY[model]
    cant = np.deg2rad(cant_angle_deg)
    axes = [
        [np.sin(cant) * np.cos(az), np.sin(cant) * np.sin(az), np.cos(cant)]
        for az in np.deg2rad([45, 135, 225, 315])
    ]
    return [ReactionWheel(f"RW-{index + 1}", axis, **spec) for index, axis in enumerate(axes)]


def import_wheel_models(path: Union[str, Path]) -> list[dict[str, Any]]:
    """Read safe CSV/JSON wheel performance records without axis assignment."""
    source = Path(path)
    if source.suffix.lower() == ".json":
        data = json.loads(source.read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else [data]
    elif source.suffix.lower() == ".csv":
        with source.open(newline="", encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
    else:
        raise ValueError("Wheel library import supports CSV or JSON")
    required = {
        "name",
        "wheel_inertia_kgm2",
        "max_torque_Nm",
        "max_momentum_Nms",
        "max_speed_rpm",
    }
    result = []
    for row in rows:
        if not required.issubset(row):
            raise ValueError(f"Wheel model is missing fields: {sorted(required - set(row))}")
        result.append(
            {
                "name": str(row["name"]),
                **{key: float(row[key]) for key in required - {"name"}},
            }
        )
    return result
