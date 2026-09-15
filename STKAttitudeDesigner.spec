# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir build for the Qt/VTK desktop application."""

from PyInstaller.utils.hooks import collect_data_files

datas = [
    ("assets", "assets"),
    ("examples", "examples"),
    ("docs/wiki", "docs/wiki"),
    ("docs/ux_ui_parameter_help_catalog.md", "docs"),
]
datas += collect_data_files("pyvista")
datas += collect_data_files("matplotlib")

hiddenimports = [
    "matplotlib.backends.backend_qtagg",
    "PySide6.QtOpenGLWidgets",
    "vtkmodules.qt.QVTKRenderWindowInteractor",
]

a = Analysis(
    ["scripts/frozen_entry.py"],
    pathex=["src"],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "_pytest",
        "pkg_resources",
        "pytest",
        "PyQt5",
        "PyQt6",
        "setuptools",
        "tkinter",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="STK Attitude Designer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="STK Attitude Designer",
)
