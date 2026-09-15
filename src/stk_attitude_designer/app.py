"""Qt application construction."""

import sys

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow


def create_application(argv=None) -> tuple[QApplication, MainWindow]:
    app = QApplication.instance() or QApplication(argv or sys.argv)
    app.setApplicationName("STK Attitude Designer")
    app.setOrganizationName("OpenAI")
    window = MainWindow()
    return app, window
