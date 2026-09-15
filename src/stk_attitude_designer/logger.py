"""Application logging infrastructure for STK Attitude Designer."""

from __future__ import annotations

import logging
import os
import tempfile
import typing
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .resources import is_frozen

_LOG_FILE_PATH: typing.Optional[Path] = None
_HANDLER_MARKER = "_stk_attitude_designer_handler"


def get_default_log_dir() -> Path:
    """Determine a safe, writable directory for application logs.

    Tries the repository root `logs/` directory first. If not writable,
    falls back to a user-local directory, and finally to a temporary directory.
    """
    if not is_frozen():
        repo_root = Path(__file__).resolve().parents[2]
        candidate = repo_root / "logs"
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            test_file = candidate / ".write_test"
            test_file.touch(exist_ok=True)
            test_file.unlink(missing_ok=True)
            return candidate
        except OSError:
            pass

    local_app_data = os.environ.get("LOCALAPPDATA")
    fallback = (
        Path(local_app_data) / "STK Attitude Designer" / "logs"
        if local_app_data
        else Path.home() / ".stk_attitude_designer" / "logs"
    )
    try:
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback
    except OSError:
        pass

    temp_dir = Path(tempfile.gettempdir()) / "stk_attitude_designer_logs"
    temp_dir.mkdir(parents=True, exist_ok=True)
    return temp_dir


def setup_logging(level: int = logging.INFO) -> typing.Optional[Path]:
    """Configure console and rotating file logging for the application.

    Parameters
    ----------
    level : int
        The root logging level (default: logging.INFO).

    Returns
    -------
    Optional[Path]
        The path to the active log file, or None if file logging could not be enabled.
    """
    global _LOG_FILE_PATH

    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"
    formatter = logging.Formatter(log_format, datefmt=date_format)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Remove previous handlers created by this module to prevent duplicate logs
    for handler in list(root_logger.handlers):
        if getattr(handler, _HANDLER_MARKER, False):
            root_logger.removeHandler(handler)

    # Console stream handler
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)
    setattr(console_handler, _HANDLER_MARKER, True)
    root_logger.addHandler(console_handler)

    # Rotating file handler (5 MB, 2 backups, UTF-8)
    try:
        log_dir = get_default_log_dir()
        log_path = log_dir / "stk_attitude_designer.log"
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=2,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        setattr(file_handler, _HANDLER_MARKER, True)
        root_logger.addHandler(file_handler)
        _LOG_FILE_PATH = log_path
        logging.getLogger(__name__).info("Logging initialized. Active log file: %s", log_path)
    except Exception as exc:  # noqa: BLE001
        logging.getLogger(__name__).warning(
            "File logging could not be initialized (%s); continuing with console output only.",
            exc,
        )
        _LOG_FILE_PATH = None

    return _LOG_FILE_PATH


def get_log_file_path() -> typing.Optional[Path]:
    """Return the active log file path, or the predicted candidate path."""
    if _LOG_FILE_PATH is not None:
        return _LOG_FILE_PATH
    try:
        candidate = get_default_log_dir() / "stk_attitude_designer.log"
        return candidate
    except Exception:  # noqa: BLE001
        return None
