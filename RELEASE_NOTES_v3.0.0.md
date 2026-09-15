# STK Attitude Designer 3.0.0

This is the first packaged and reproducible release of the existing STK Attitude Designer
3.x codebase. It establishes one source tree for both a standalone Windows x64 application
and a source installation supported on CPython 3.9.4 and later compatible versions.

## Highlights

- Basic Analysis and Advanced Analysis workspaces backed by one project model.
- Sequential attitude programming with Hold, Slew, repeating Scan, and custom CSV profiles.
- Triangular, sinusoidal, multi-axis, and jerk-limited S-curve kinematics.
- Preliminary ADCS analysis covering rigid-body torque, mass/inertia, reaction-wheel
  allocation, wheel momentum/RPM, disturbances, payload, power proxy, Monte Carlo, and
  optimization workflows.
- Synchronized Matplotlib plots, timeline controls, and a PyVista/VTK 3D spacecraft view.
- Project save/load, CSV outputs, and locally validated STK 13 quaternion `.a` export.
- MkDocs technical wiki and contextual engineering help.
- Explicit, tested CPython 3.9.4 support with a fully pinned Windows x64 wheelhouse workflow.
- Standalone Windows x64 `onedir` distribution that includes Python, Qt, VTK, NumPy, SciPy,
  Matplotlib, application resources, examples, and wiki sources.

## Compatibility and packaging

- Release version: `3.0.0` (preserving the version already established by the project).
- Minimum Python: CPython `3.9.4`.
- Validated development Python: CPython `3.12.10`.
- Windows package: PyInstaller `6.15.0`, `onedir`, zipped for distribution.
- Reproducible environment: `requirements-py39.txt`.
- Offline preparation: `scripts/build_py39_wheelhouse.ps1`.

## Known limitations

- Direct automation through the optional STK Python API requires a compatible local STK/API
  installation. Creating and validating STK `.a` files does not require STK.
- The Windows binary is unsigned; Windows reputation or enterprise application-control rules
  may warn or block it. Use the supported Python 3.9.4 route on such systems.
- The release is Windows x64. No macOS or Linux binary is produced.
- A real local graphics driver is required for the embedded VTK/OpenGL view. Headless/offscreen
  environments can exercise the rest of the GUI while omitting that renderer.
- The full dependency wheelhouse is intentionally staged separately because it is large; it is
  not embedded in the source ZIP.
