# STK Attitude Designer 3.0.0 release build report

This report retains the requested `release_v1_build_report.md` filename, while the release
version remains `3.0.0`: that version already existed in the project and was not reset to
`1.0.0`.

## 1. Initial environment

- Host: Windows 10/11 x64 (`10.0.26100`).
- Development interpreter found: CPython `3.12.10`.
- Project metadata before migration: version `3.0.0`, `requires-python = ">=3.11"`.
- Repository state: no `.git` directory was present.
- Major runtime libraries: PySide6, NumPy, SciPy, Matplotlib, PyVista, PyVistaQt, and VTK.
  Pandas was not used. STK's Python API was optional.
- Baseline on Python 3.12.10: `184 passed, 1 skipped`; `compileall` passed. The unrestricted
  repository-wide Ruff scan found 25 issues, mainly generated/scratch files plus three script
  findings. Scientific source tests were already healthy.

## 2. Python compatibility issues found

- PEP 604 union annotations (`X | None`, `A | B`).
- `dataclass(slots=True)`, unavailable in Python 3.9.
- `zip(strict=...)` and `itertools.pairwise`, introduced after Python 3.9.
- `datetime.UTC` and the newer `Path.write_text(..., newline=...)` interface.
- A newer PyVista `extract_surface(algorithm=...)` call.
- Source-checkout-relative assets and logs that were unsuitable for a frozen application.
- The original package `__main__.py` used a relative import and was not a safe standalone
  PyInstaller script entry point.
- PyInstaller transitively collected test-only `pytest/pkg_resources` code through SciPy; its
  runtime hook then failed before application startup because `jaraco` was absent.

No `match/case`, `typing.Self`, `TypeAliasType`, `tomllib`, or incompatible asyncio API was
required. Project schemas, attitude semantics, and persistence formats did not need changes.

## 3. Source changes for Python 3.9.4

- Replaced all annotation union operators with `typing.Optional`/`typing.Union` and retained
  built-in generics supported by 3.9.
- Removed the post-3.9 `slots` dataclass argument without changing field or frozen semantics.
- Added `_compat.py` implementations for strict zip and pairwise behavior.
- Replaced post-3.9 standard-library calls with equivalent Python 3.9 implementations.
- Added `resources.py` to resolve checkout, installed, and PyInstaller `_MEIPASS` resources.
- Made frozen logs use `%LOCALAPPDATA%\STK Attitude Designer\logs`.
- Added a dedicated frozen launcher with `multiprocessing.freeze_support()`.
- Kept all project JSON, STK `.a`, coordinate, quaternion, and numerical conventions intact.
- Added compatibility/resource regression tests and a Windows CI matrix for 3.9.4 and 3.12.

## 4. Dependency compatibility matrix

| Component | Tested release | Python 3.9 rationale |
|---|---:|---|
| NumPy | 2.0.2 | Last compatible NumPy 2.0 line used with this stack |
| SciPy | 1.13.1 | Compatible Windows CPython 3.9 wheel |
| PySide6 | 6.8.3 | Provides CPython 3.9 ABI3 Windows wheels |
| Matplotlib | 3.9.4 | Compatible Windows CPython 3.9 wheel |
| PyVista | 0.45.3 | Compatible with Python 3.9 and VTK 9.4 |
| PyVistaQt | 0.11.2 | Compatible Qt interactor layer |
| VTK | 9.4.2 | Compatible Windows CPython 3.9 wheel |
| pytest / pytest-qt | 8.4.2 / 4.5.0 | Tested 3.9 development stack |
| Ruff | 0.12.12 | Pinned release lint tool with Python 3.9 target |
| PyInstaller | 6.15.0 | Tested Windows standalone builder |
| MkDocs / Material | 1.6.1 / 9.6.23 | Tested documentation build |

Runtime, development, documentation, build, and optional model dependencies are separated in
`pyproject.toml`. Version ranges there allow compatible maintenance updates; the exact tested
environment is locked separately.

## 5. Exact pinned package versions

`requirements-py39.txt` is the authoritative complete 67-package lock. The principal pins are:
`numpy==2.0.2`, `scipy==1.13.1`, `PySide6==6.8.3`,
`PySide6_Addons==6.8.3`, `PySide6_Essentials==6.8.3`, `shiboken6==6.8.3`,
`matplotlib==3.9.4`, `pyvista==0.45.3`, `pyvistaqt==0.11.2`, `vtk==9.4.2`,
`pytest==8.4.2`, `pytest-qt==4.5.0`, `ruff==0.12.12`,
`pyinstaller==6.15.0`, `mkdocs==1.6.1`, `mkdocs-material==9.6.23`,
`setuptools==75.8.2`, `wheel==0.45.1`, and `pip==25.3`.

## 6. Python 3.9.4 test result

- Interpreter: `Python 3.9.4` exactly.
- Full suite: `186 passed, 2 skipped` in 23.26 seconds.
- Skips: optional local STK API integration and the VTK renderer in Qt offscreen mode.
- Ruff 0.12.12: passed for `src tests scripts`.
- `python -m compileall -q src`: passed.
- Native GUI: main window, initial solution, and a live VTK interactor all confirmed; the
  process closed cleanly.

The suite covers triangular and sinusoidal scans, jerk-limited S-curves, combined roll/pitch/yaw,
SO(3) body rates, rigid-body torque, reaction-wheel allocation, momentum/RPM, project round trips,
CSV output, and STK quaternion export with established scientific tolerances.

## 7. Modern Python test result

- Interpreter: CPython `3.12.10`.
- Full suite: `186 passed, 2 skipped` in 27.23 seconds.
- `compileall`: passed.
- One PyVista future warning was emitted by the newer development environment; behavior passed.
- Release linting is intentionally run with the locked Ruff 0.12.12. Ruff 0.16.6 is outside the
  declared `<0.13` tool range and proposes post-3.9 annotation rewrites that this migration must
  not adopt.

## 8. PyInstaller strategy

`STKAttitudeDesigner.spec` is the versioned build definition. It analyzes the absolute-import
launcher, includes Qt OpenGL, the VTK Qt interactor, Matplotlib's QtAgg backend, PyVista and
Matplotlib data, application assets, examples, and wiki sources. Test-only `pytest`, `_pytest`,
`setuptools`, and `pkg_resources` are excluded from the runtime graph.

## 9. Onefile vs onedir decision

`onedir` was selected. Qt and VTK are large plugin/DLL ecosystems; keeping the runtime directory
avoids onefile extraction latency, antivirus friction, and plugin discovery failures. The complete
directory is delivered as one ZIP. A onefile artifact is not claimed.

## 10. Assets and hidden imports handled

- Included: `assets/`, `examples/`, `docs/wiki/`, parameter-help documentation, PyVista data, and
  Matplotlib data.
- Hidden imports: `matplotlib.backends.backend_qtagg`, `PySide6.QtOpenGLWidgets`, and
  `vtkmodules.qt.QVTKRenderWindowInteractor`.
- Paths are independent of the current working directory in checkout, wheel, and frozen modes.
- Regression tests exercise source and simulated frozen resource roots.

## 11. Frozen-app validation

The final ZIP was extracted to an independently named directory under `%TEMP%`, outside the
repository. The executable reached input-idle state, exposed the exact window title
`STK Attitude Designer — Untitled`, initialized logging under `%LOCALAPPDATA%`, completed the
initial attitude calculation, and closed cleanly. No checkout path was used. A diagnostic console
build first exposed and enabled correction of the test-only `pkg_resources/jaraco` collection bug;
the shipped build is the corrected windowed build.

The native 3.9 run confirms that the real (non-offscreen) Qt/PyVista/VTK interactor initializes.
GUI regression tests cover Basic/Advanced editing, timeline and scan sequences, plots, geometry,
inertia, reaction wheels, save/open, CSV, and STK export.

## 12. Source-distribution validation

A standard `py3-none-any` wheel was built from `pyproject.toml`. In a new temporary Python 3.9.4
virtual environment, all 67 locked dependencies were installed with `--no-index` from the local
wheelhouse, followed by the application wheel. `pip check` reported no broken requirements. The
installed package reported version `3.0.0` and generated a 1,201-sample reference solution.

## 13. Offline/wheelhouse procedure

On an online Windows x64 machine:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_py39_wheelhouse.ps1 -Python python
```

The script forces `--implementation cp --python-version 39 --abi cp39 --platform win_amd64` and
`--only-binary=:all:`. The validated staging wheelhouse contains 67 files (387,485,313 bytes).
On the restricted PC:

```powershell
python -m pip install --no-index --find-links wheelhouse -r requirements-py39.txt
python -m pip install --no-index --no-build-isolation -e . --no-deps
```

## 14. Git initialization and status

No prior repository existed, so Git was initialized only after application, tests, frozen build,
and clean-install validation succeeded. Generated environments, caches, logs, documentation site,
wheelhouse, build, dist, and release staging are ignored. Source, tests, docs, build scripts, the
lock file, and the official `.spec` remain versioned. No remote is invented.

## 15. Commit hash

Release commit: `$Format:%H$`. Git substitutes the exact hash in the source archive through
`.gitattributes`; in a checkout it can be resolved with `git rev-parse v3.0.0^{commit}`.

## 16. Tag

Annotated tag: `v3.0.0`, message `STK Attitude Designer v3.0.0`. It is created only after the
validated release commit and points to the code used for the final artifacts.

## 17. Release artifacts

- `release/STK-Attitude-Designer-v3.0.0-win64.zip`: standalone Windows x64 onedir package.
- `release/STK-Attitude-Designer-v3.0.0-source.zip`: clean tagged source archive.
- `release/stk_attitude_designer-3.0.0-py3-none-any.whl`: Python package wheel.
- `release/SHA256SUMS.txt`: authoritative checksums for staged release files.
- `requirements-py39.txt`: included in the source archive.
- `wheelhouse/`: locally validated offline dependency set, intentionally not committed or placed
  inside the smaller source release.

## 18. SHA-256 hashes

The exact SHA-256 values for the Windows ZIP, tagged source ZIP, and Python wheel are recorded in
`release/SHA256SUMS.txt`, generated after the final commit. This external manifest is authoritative:
embedding final artifact hashes inside their own tagged source input would create a circular and
non-reproducible release process.

## 19. Known limitations

- Direct STK API automation needs a compatible local STK/API installation; `.a` creation does not.
- The Windows executable is unsigned and can be blocked by enterprise application-control policy.
- Windows x64 is the only binary target in this release.
- VTK/OpenGL needs a usable graphics driver. Offscreen test runs omit the renderer, while native
  Python 3.9 and frozen Windows runs were validated with it.
- No remote repository exists, so no push or hosted GitHub release was attempted.

## 20. Exact commands to reproduce the build

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U "pip<26"
python -m pip install -r requirements-py39.txt
python -m pip install -e . --no-deps
powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1
```

The build script enforces Python 3.9.4, optionally runs pytest/Ruff/compileall, cleans generated
build directories, invokes the versioned spec, creates the Windows ZIP and Python wheel, creates a
Git source archive when Git is present, and writes SHA-256 checksums.

## 21. Exact command to run from Python 3.9.4

```powershell
python -m stk_attitude_designer
```

The assisted route is:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_py39.ps1 -Install
```

## 22. Exact command to run the wiki

```powershell
python -m mkdocs serve
```

The strict static build validation command is `python -m mkdocs build --strict`; it passed with
MkDocs 1.6.1 and Material 9.6.23.
