# Master Implementation Prompt for Codex: Phase 7 — GUI Panels, 2D Basemap & 3D Mission View

> **INSTRUCTION FOR CODEX**:
> You are acting as the Principal Desktop Software Engineer and Spacecraft UI/Visualization Architect.
> Your task is to implement **PHASE 7: GUI Panels, 2D Basemap & 3D Mission View** of `STK Attitude Designer v4`.
> This prompt is completely self-contained. It provides the architectural blueprint, data boundaries, widget specifications, antimeridian math, visual rules, test suites, and git instructions required for execution.

---

## 1. Branch, Baseline & Core Principles

- **Active Git Branch**: `feature/v4-mission-geometry`
- **Current Baseline Commit**: `d11a3dc` (Phase 6 complete: unified mission pipeline).
- **Test Baseline**: 390 passed, 2 skipped (Python 3.9.4 & 3.12.10).
- **Python Compatibility**: Must maintain 100% execution on Python 3.9.4. All new files must include `from __future__ import annotations`.

### Critical Implementation Warnings for Codex
1. **[WARNING-A] GUI Must Consume `MissionSolution`**:
   The GUI layer must NEVER re-evaluate astrodynamics, ray-tracing, FMC pointing laws, or ADCS inverse dynamics in widgets. All results come strictly from `MissionSolution` returned by `pipeline.mission_pipeline.solve_mission(project, context)`.
2. **[WARNING-B] No Recalculation on Camera / Map Navigation**:
   Camera rotation, zoom, panning, layer toggles, and map dragging must NEVER trigger `CalculationTask` or increment project revisions.
3. **[WARNING-C] Single Shared Geometry Data Source**:
   The 2D map and 3D mission view must consume the exact same arrays from `MissionSolution.mission_geometry` and `MissionSolution.orbit`. Never duplicate coordinate transformations.
4. **[WARNING-D] Single Master Time Cursor**:
   The existing `PlaybackController` in `main_window.py` is the single global clock. Its `time_changed` signal drives the 2D map satellite marker, 3D satellite pose & frustum, attitude plot cursor, timeline scrubber, and telemetry bar simultaneously.
5. **[WARNING-E] Fast 3D Transform Caching (No Per-Frame Mesh Rebuilding)**:
   Do NOT re-create the WGS84 globe, orbit polyline, or CAD meshes during playback. Update satellite position and attitude via `actor.SetUserMatrix()`. Update frustum vertices in-place on a fixed 5-point `vtkPolyData`.
6. **[WARNING-F] Explicit Antimeridian Handling on 2D Map**:
   Split ground track polylines and footprint polygons cleanly at $\lambda = \pm 180^\circ$. Never draw horizontal streaks across the map canvas.
7. **[WARNING-G] Zero Network Dependencies (100% Offline)**:
   Use embedded Natural Earth coastlines (`src/stk_attitude_designer/gui/resources/basemap/coastlines_110m.npz` or bundle via NumPy). Zero HTTP requests, zero external map tile servers.
8. **[WARNING-H] Target Pointing is an Explicit Non-Goal**:
   Do NOT implement ground target catalogs, target tracking laws, or access analysis. v4 focuses on programmatic attitude and dynamic FMC along-track slowdown.
9. **[WARNING-I] Do Not Implement a New Scientific Solver**:
   All science is fixed in Phases 1–6. The UI only formats, displays, and interacts.

---

## 2. Architecture & File Structure to Create / Modify

```
src/stk_attitude_designer/
├── ui/
│   ├── mission_presentation.py       # [NEW] Presentation adapter & formatting for MissionSolution
│   ├── orbit_panel.py                # [NEW] Orbit configuration panel (TLE / Keplerian)
│   ├── sensor_panel.py               # [NEW] Sensor optics & FOV panel
│   ├── fmc_panel.py                  # [NEW] Forward Motion Compensation panel
│   ├── map_2d_widget.py              # [NEW] Matplotlib 2D ground track & footprint map
│   ├── main_window.py                # [MODIFY] Wire solve_mission(), navigation, status badges
│   ├── project_summary.py            # [MODIFY] Display v4 Mission Summary card & tri-state badges
│   ├── timeline_widget.py            # [MODIFY] Add FMC pointing track overlay
│   └── parameter_help.py             # [MODIFY] Add ORB01-ORB08, SEN01-SEN06, FMC01-FMC08
├── viewer/
│   └── viewer3d.py                   # [MODIFY] Upgrade to Mission 3D View (WGS84 globe, frustum)
└── resources/
    └── basemap/
        └── coastlines_110m.npz       # [NEW] Bundled vector coastlines
```

---

## 3. Step-by-Step Implementation Instructions

### Step 3.1: Implement `MissionPresentationModel` (`ui/mission_presentation.py`)
Create a dedicated presentation adapter that wraps `MissionSolution` and extracts human-readable strings, clamps, and caches:
- `nominal_ground_speed_str`: e.g. `"7.04 km/s"`
- `desired_ground_speed_str`: e.g. `"2.11 km/s"`
- `achieved_ground_speed_str`: e.g. `"2.11 km/s"`
- `residual_speed_str`: e.g. `"< 0.001 m/s"`
- `slowdown_requested_str`: e.g. `"70.0%"`
- `slowdown_achieved_str`: e.g. `"70.0%"`
- `swath_width_str`: e.g. `"14.69 km"`
- `limiting_constraint_str`: e.g. `"RW-2 Motor Torque (0.029 Nm / 0.050 Nm — 41.2% Margin)"`
- `tri_state_badges`: Returns `(geometry_badge, adcs_badge, fmc_badge)` with colors `#10b981` (PASS), `#f59e0b` (WARNING), `#ef4444` (FAIL).

### Step 3.2: Implement `OrbitPanel` (`ui/orbit_panel.py`)
- Radio buttons: `[TLE / SGP4]` vs `[Keplerian Elements]`.
- TLE sub-form: Line 1 and Line 2 text boxes with automatic validation (length 69, checksums, catalog matching). Display parsed readouts: NORAD Cat ID, Epoch UTC, Inclination, Eccentricity, RAAN, Arg of Perigee, Mean Motion.
- Keplerian sub-form: Numeric inputs for Semi-Major Axis ($a$), Eccentricity ($e$), Inclination ($i$), RAAN ($\Omega$), Arg of Perigee ($\omega$), Mean Anomaly ($M_0$). Enforce guardrails ($e \in [0, 0.999]$, $a > 6378.137\text{ km}$, $i \in [0, 180^\circ]$).
- Presets dropdown: `SSO 561 km (10:30 LTDN)`, `ISS Orbit 410 km`, `Starlink 550 km`, `Molniya 63.4°`, `GEO 35786 km`.
- Emits standard `changed` signal on user edits.

### Step 3.3: Implement `SensorPanel` (`ui/sensor_panel.py`)
- Sensor type radio buttons: `[Rectangular FOV]` vs `[Conical FOV]`.
- Rectangular: Across-Track FOV ($\text{FOV}_x$) and Along-Track FOV ($\text{FOV}_y$) in degrees.
- Conical: Cone Half-Angle ($\gamma$) and perimeter discretization ($N$, default 32).
- Mounting offsets: Euler YPR angles (Yaw, Pitch, Roll in deg) and Body translation offsets ($d_x, d_y, d_z$ in meters).
- Live calculated nadir readouts: Swath Width [km] and Along-Track Footprint Length [km].

### Step 3.4: Implement `FMCPanel` (`ui/fmc_panel.py`)
- Master toggle checkbox: `[✔] Enable Forward Motion Compensation`.
- Mode radio buttons: `[Off]`, `[Slowdown Factor]`, `[Ground Lock]`.
- Slowdown Factor slider ($0 - 100\%$) and double spinbox ($0.0 - 1.0$).
- Timing inputs: Start time ($t_{\text{start}}$), End time ($t_{\text{end}}$), Transition duration ($t_{\text{ramp}}$), Max off-nadir angle ($\theta_{\max}$).
- Diagnostics display: Nominal, Desired, Achieved ground speeds and residual error.
- Feasibility card: Displays Geometry, ADCS, and Combined status badges.
- `[ ⚡ Auto-Calculate s_max ]` button: Runs the Phase 5 trade study in the background and displays recommended `s_max` in a distinct label **without overwriting the user's requested slider**. Displays `[ Apply s_max ]` button to allow deliberate adoption.

### Step 3.5: Implement `GroundTrackMapWidget` (`ui/map_2d_widget.py`)
- Equirectangular projection: $[-180, +180] \times [-90, +90]$.
- Canvas: Matplotlib `FigureCanvasQTAgg` styled with dark theme (`#0a0d14` ocean, `#161d27` land, `#334155` coastlines).
- Bundles or loads embedded Natural Earth coastlines (`coastlines_110m.npz`).
- Implements `split_track_at_antimeridian()` to eliminate horizontal wrap streaks at $\pm 180^\circ$.
- Renders:
  - Sub-satellite ground track polyline (past track in solid cyan `#0284c7`, future in dashed).
  - Sub-satellite point marker (yellow `#facc15` circle with direction arrow).
  - Instantaneous sensor footprint polygon (emerald green `#10b981` outline with $\alpha = 0.25$ fill).
  - Boresight ground intercept crosshair (`#34d399`).
  - Accumulated swath ribbon when `[✔] Show Swath Trail` is checked.
- Navigation actions: `[ Fit Orbit ]`, `[ Fit Footprint ]`, `[ Global View ]`, `[ Clear Trail ]`.
- Status coordinate readout on mouse hover.

### Step 3.6: Upgrade `AttitudeViewer` / `MissionViewer3D` (`viewer/viewer3d.py`)
- Integrates native PyVista `QtInteractor`.
- Builds static WGS84 ellipsoid ($a = 6378.137\text{ km}, b = 6356.752\text{ km}$) with dark slate shading (`#161d27`), equator ring (`#38bdf8`), and 30° grid lines.
- Renders 3D orbit path polyline in ECEF coordinates.
- Positions procedural NewSpace satellite CAD model at $\mathbf{r}_{\text{ECEF}}(t)$ with attitude orientation matrix $\mathbf{R}_{\text{final}}(t)$.
- Updates satellite pose via `actor.SetUserMatrix()` for 60 FPS performance without mesh rebuilding.
- Renders dynamic 3D optical sensor frustum (4-sided pyramid or cone) terminating on WGS84 surface.
- Implements 6 Camera Presets: `[ Earth Overview ]`, `[ Follow Satellite ]`, `[ Orbit Plane ]`, `[ Nadir ]`, `[ Payload View ]`, `[ Spacecraft Close-up ]`.
- Layer toggles: Earth, Orbit, Satellite, Frustum, Footprint (Default ON); Body axes, VVLH, RW axes (Default OFF).

### Step 3.7: Main Window & Timeline Orchestration (`ui/main_window.py`)
- In `CalculationTask`: Call `pipeline.mission_pipeline.solve_mission(self.project, context)`.
- In `_calculated`:
  - Receive `MissionSolution`.
  - Pass `MissionSolution` to `MissionPresentationModel`.
  - Update `ProjectSummaryWidget` with v4 Mission Summary card and tri-state feasibility badges.
  - Update `GroundTrackMapWidget.set_solution(solution)`.
  - Update `MissionViewer3D.set_solution(solution)`.
  - Update `PlotPanel.set_solution(solution)`.
- Add FMC overlay track to `TimelineWidget`: Displays shaded horizontal bar with diagonal hatched transition ramps.
- Update `parameter_help.py`: Register `ORB01–ORB08`, `SEN01–SEN06`, `FMC01–FMC08`.

---

## 4. Acceptance Criteria & Test Verification

Codex must run the full test suite and verify that all 390 baseline tests pass plus new Phase 7 tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -p no:cacheprovider --basetemp=build\pytest_temp -q
```

All 6 Manual Acceptance Workflows from Doc 24 (Workflows A to F) must be executable:
- **Workflow A**: Nominal Keplerian SSO 561 km pass with Roll scan $\pm 6^\circ$ and FMC Off.
- **Workflow B**: FMC Slowdown 70% reducing along-track ground velocity from $7.04\text{ km/s}$ to $2.11\text{ km/s}$ while preserving Roll amplitude.
- **Workflow C**: FMC Ground Lock holding footprint stationary on Earth surface ($v = 0.00\text{ m/s}$).
- **Workflow D**: Actuator undersizing properly displaying Geometry `PASS` and ADCS `FAIL`.
- **Workflow E**: Basic $\leftrightarrow$ Advanced mode parameter synchronization.
- **Workflow F**: Interactive timeline scrubbing across 60 seconds with locked 60 FPS synchronization across 2D map, 3D view, plots, and clocks.

---

## 5. Git Commit Instruction

When Phase 7 is fully implemented and tested, commit with the exact message format:
```bash
git add .
git commit -m "feat(v4): implement Phase 7 GUI panels, 2D basemap and 3D mission view"
```
