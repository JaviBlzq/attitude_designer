"""Build the packaged NumPy coastline asset from Natural Earth GeoJSON."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / "build" / "phase7_assets" / "ne_110m_coastline.geojson"
    destination = (
        root / "src" / "stk_attitude_designer" / "resources" / "basemap" / "coastlines_110m.npz"
    )
    payload = json.loads(source.read_text(encoding="utf-8"))
    longitude: list[float] = []
    latitude: list[float] = []
    for feature in payload["features"]:
        geometry = feature["geometry"]
        parts = geometry["coordinates"]
        if geometry["type"] == "LineString":
            parts = [parts]
        for part in parts:
            for lon, lat, *_ in part:
                longitude.append(float(lon))
                latitude.append(float(lat))
            longitude.append(np.nan)
            latitude.append(np.nan)
    destination.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        destination,
        longitude_deg=np.asarray(longitude, dtype=np.float32),
        latitude_deg=np.asarray(latitude, dtype=np.float32),
        source=np.asarray("Natural Earth ne_110m_coastline, public domain"),
    )


if __name__ == "__main__":
    main()
