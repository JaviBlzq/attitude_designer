"""STK Attitude Designer."""

import os
import tempfile
from pathlib import Path

__version__ = "3.0.0"


def _configure_runtime_environment() -> None:
    """Keep Matplotlib cache writes in a directory available to restricted PCs."""
    if "MPLCONFIGDIR" in os.environ:
        return
    cache_dir = Path(tempfile.gettempdir()) / "stk_attitude_designer" / "matplotlib"
    cache_dir.mkdir(parents=True, exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(cache_dir)


_configure_runtime_environment()
