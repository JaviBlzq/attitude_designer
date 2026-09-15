"""Resolve runtime data from a source checkout or a frozen application."""

import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return whether the process is running from a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None))


def application_root() -> Path:
    """Return the root containing bundled ``assets`` and ``examples``."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parents[2]


def resource_path(*parts: str) -> Path:
    """Return an absolute path to application data without using the CWD."""
    return application_root().joinpath(*parts)
