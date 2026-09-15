"""Download the optional compact NASA Mir GLB model."""

from pathlib import Path
from urllib.request import urlopen

import trimesh

URL = "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/3D%20Models/Mir/Mir.glb"
OUTPUT = Path(__file__).parents[1] / "assets" / "models" / "NASA_Mir.glb"
CONVERTED = Path(__file__).parents[1] / "assets" / "models" / "NASA_Mir.stl"


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with urlopen(URL, timeout=30) as response:
        data = response.read()
    if not data.startswith(b"glTF"):
        raise RuntimeError("Downloaded data is not a binary glTF file")
    OUTPUT.write_bytes(data)
    scene = trimesh.load(OUTPUT)
    mesh = scene.to_geometry() if isinstance(scene, trimesh.Scene) else scene
    mesh.export(CONVERTED)
    print(f"Downloaded {len(data):,} bytes to {OUTPUT}")
    print(f"Converted {len(mesh.faces):,} faces to {CONVERTED}")


if __name__ == "__main__":
    main()
