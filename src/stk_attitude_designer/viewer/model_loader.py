"""Spacecraft model loading with realistic procedural new-space Earth observation satellite."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Optional, Tuple

import numpy as np
import pyvista as pv

from ..resources import resource_path

if TYPE_CHECKING:
    from ..adcs.inertia import SpacecraftGeometry


def bundled_model_path() -> Path:
    """Locate the optional source-tree model without making it a runtime requirement."""
    return resource_path("assets", "models", "NASA_Mir.stl")


def build_newspace_spacecraft(geometry: Optional[SpacecraftGeometry] = None) -> pv.PolyData:
    """Build a realistic ~100 kg new-space Earth observation microsatellite.

    Consists of:
    - Compact rectangular satellite bus (Lx, Ly, Lz)
    - Two deployable solar array wings extending along +/- Y with mounting yokes
    - Earth observation optical telescope barrel & baffle aperture on +Z (Nadir/Boresight)
    - Star tracker optical sensor baffles
    - Zenith GNSS patch antenna on -Z
    - High-gain communications patch antenna on +X

    Dimensions are tied directly to SpacecraftGeometry (single source of truth).
    """
    from ..adcs.inertia import SOLAR_YOKE_LENGTH_M, SpacecraftGeometry

    geom = geometry if geometry is not None else SpacecraftGeometry()
    geom.validate()
    lx, ly, lz = geom.bus_x_m, geom.bus_y_m, geom.bus_z_m

    # 1. Central bus
    bus = pv.Box(bounds=(-lx / 2, lx / 2, -ly / 2, ly / 2, -lz / 2, lz / 2)).triangulate()

    # 2. Solar Array Wings (+Y and -Y)
    lp = geom.solar_array_length_m
    wp = geom.solar_array_width_m
    tp = geom.solar_array_thickness_m
    yoke = SOLAR_YOKE_LENGTH_M

    # +Y Wing
    yoke_pos = pv.Cylinder(
        center=(0.0, ly / 2.0 + yoke / 2, 0.0),
        direction=(0, 1, 0),
        radius=0.018,
        height=yoke,
        resolution=16,
    ).triangulate()
    panel_pos = pv.Box(
        bounds=(-wp / 2.0, wp / 2.0, ly / 2.0 + yoke, ly / 2.0 + yoke + lp, -tp / 2.0, tp / 2.0)
    ).triangulate()

    # -Y Wing
    yoke_neg = pv.Cylinder(
        center=(0.0, -(ly / 2.0 + yoke / 2), 0.0),
        direction=(0, 1, 0),
        radius=0.018,
        height=yoke,
        resolution=16,
    ).triangulate()
    panel_neg = pv.Box(
        bounds=(
            -wp / 2.0,
            wp / 2.0,
            -(ly / 2.0 + yoke + lp),
            -(ly / 2.0 + yoke),
            -tp / 2.0,
            tp / 2.0,
        )
    ).triangulate()

    # 3. Optical Payload (Telescope Aperture on +Z face)
    d = geom.payload_aperture_diameter_m
    h = geom.payload_baffle_length_m
    axis_index = "XYZ".index(geom.payload_boresight_axis[-1])
    direction = np.eye(3)[axis_index] * (-1 if geom.payload_boresight_axis[0] == "-" else 1)
    face = (lx, ly, lz)[axis_index] / 2
    payload_barrel = pv.Cylinder(
        center=direction * (face + h / 2),
        direction=direction,
        radius=d / 2.0,
        height=h,
        resolution=32,
    ).triangulate()
    hood_rim = pv.Cylinder(
        center=direction * (face + h - 0.015),
        direction=direction,
        radius=d / 2.0 + 0.015,
        height=0.03,
        resolution=32,
    ).triangulate()

    # 4. Satellite Subsystems
    # Star tracker optical baffles on -X face (angled outward for wide baseline)
    st1 = pv.Cylinder(
        center=(-lx / 2.0 - 0.035, ly / 4.0, lz / 4.0),
        direction=(-1.0, 0.2, 0.2),
        radius=0.03,
        height=0.07,
        resolution=16,
    ).triangulate()
    st2 = pv.Cylinder(
        center=(-lx / 2.0 - 0.035, -ly / 4.0, lz / 4.0),
        direction=(-1.0, -0.2, 0.2),
        radius=0.03,
        height=0.07,
        resolution=16,
    ).triangulate()

    # Zenith GNSS patch on -Z face
    gnss = pv.Box(bounds=(-0.05, 0.05, -0.05, 0.05, -lz / 2.0 - 0.012, -lz / 2.0)).triangulate()

    # Communications patch on +X velocity face
    comm = pv.Box(bounds=(lx / 2.0, lx / 2.0 + 0.012, -0.07, 0.07, -0.07, 0.07)).triangulate()

    # Combine into unified spacecraft mesh
    mesh = (
        bus.merge(yoke_pos)
        .merge(panel_pos)
        .merge(yoke_neg)
        .merge(panel_neg)
        .merge(payload_barrel)
        .merge(hood_rim)
        .merge(st1)
        .merge(st2)
        .merge(gnss)
        .merge(comm)
    )
    return mesh


def fallback_spacecraft(geometry: Optional[SpacecraftGeometry] = None) -> pv.PolyData:
    """Convenience alias for the procedural new-space spacecraft."""
    return build_newspace_spacecraft(geometry)


def load_model(
    path: str = "", geometry: Optional[SpacecraftGeometry] = None
) -> Tuple[pv.PolyData, Optional[str]]:
    """Load a spacecraft CAD mesh if specified, or build the new-space Earth observation spacecraft."""
    if path:
        selected = Path(path)
        if selected.is_file():
            try:
                model = pv.read(selected)
                surface = model.extract_surface().triangulate()
                surface.translate(tuple(-x for x in surface.center), inplace=True)
                surface.scale(2.5 / max(surface.length, 1e-9), inplace=True)
                return surface, None
            except Exception as exc:  # noqa: BLE001 - model readers have backend-specific errors
                return build_newspace_spacecraft(
                    geometry
                ), f"Model unavailable; procedural fallback used: {exc}"
        return build_newspace_spacecraft(geometry), "Model file missing; procedural fallback used."
    return build_newspace_spacecraft(geometry), None
