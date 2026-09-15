"""Tests for application logging infrastructure and log retrieval actions."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtWidgets import QMessageBox

from stk_attitude_designer.app import create_application
from stk_attitude_designer.logger import get_log_file_path, setup_logging


def test_setup_logging_and_file_generation(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("stk_attitude_designer.logger.get_default_log_dir", lambda: tmp_path)
    
    log_path = setup_logging(level=logging.DEBUG)
    assert log_path is not None
    assert log_path.parent == tmp_path
    assert log_path.name == "stk_attitude_designer.log"

    test_logger = logging.getLogger("test_component")
    test_logger.info("Test UTF-8 log message: Ω = 0.5 rad/s, ✓ ok")

    # Flush handlers
    for handler in logging.getLogger().handlers:
        handler.flush()

    assert log_path.is_file()
    content = log_path.read_text(encoding="utf-8")
    assert "Test UTF-8 log message: Ω = 0.5 rad/s, ✓ ok" in content
    assert "test_component" in content


def test_setup_logging_idempotence():
    # Calling setup_logging multiple times should not add redundant handlers
    setup_logging()
    initial_count = len(logging.getLogger().handlers)
    setup_logging()
    assert len(logging.getLogger().handlers) == initial_count


def test_main_window_open_log_file(qtbot, monkeypatch):
    _app, window = create_application()
    qtbot.addWidget(window)

    opened_urls = []
    monkeypatch.setattr(
        "PySide6.QtGui.QDesktopServices.openUrl",
        lambda url: opened_urls.append(url.toLocalFile()),
    )
    monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: None)

    window.open_log_file()
    # Either opened URL was recorded (if log file exists) or message box was shown
    expected_path = get_log_file_path()
    if expected_path and expected_path.is_file():
        assert len(opened_urls) == 1
        assert Path(opened_urls[0]).resolve() == expected_path.resolve()
    window.close()
