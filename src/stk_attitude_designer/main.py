import logging

from .app import create_application
from .logger import setup_logging


def main() -> int:
    setup_logging(level=logging.INFO)
    app, window = create_application()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
