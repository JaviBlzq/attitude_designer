"""Optional STK 13 Desktop integration, isolated from all core functionality."""

from importlib.util import find_spec
from pathlib import Path
from typing import Union


def stk_api_available() -> bool:
    """Return whether the STK 13 Desktop Python API can be imported."""
    try:
        return find_spec("agi.stk13.stkdesktop") is not None
    except (ImportError, ModuleNotFoundError):
        return False


def send_attitude_to_stk(path: Union[str, Path], satellite_path: str) -> None:
    """Attach to a running STK 13 Desktop and load external satellite attitude."""
    if not stk_api_available():
        raise RuntimeError("The STK 13 Python API is not installed")
    from agi.stk13.stkdesktop import STKDesktop

    desktop = STKDesktop.AttachToApplication()
    root = desktop.Root
    satellite = root.GetObjectFromPath(satellite_path)
    satellite.Attitude.External.Load(str(Path(path).resolve()))
