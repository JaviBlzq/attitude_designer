"""PyInstaller entry point for the frozen Windows application."""

from multiprocessing import freeze_support

from stk_attitude_designer.main import main


if __name__ == "__main__":
    freeze_support()
    raise SystemExit(main())
