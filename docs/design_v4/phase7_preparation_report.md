# Phase 7 Preparation & Architecture Report: GUI Panels, 2D Basemap & 3D Mission View

**Document Reference**: `docs/design_v4/phase7_preparation_report.md`
**Authors**: Senior Aerospace UX/UI Designer, Scientific Visualization Designer, Technical Documentation Architect
**Target Delivery**: Phase 7 Implementation for Codex
**Status**: COMPLETE & CERTIFIED FOR CODEX IMPLEMENTATION

---

## 1. Executive Summary

Phase 7 connects the complete, validated scientific engine of **STK Attitude Designer v4** (Phases 1–6) to the desktop user interface.

In Phase 6, a pure computational pipeline (`solve_mission(project, context) -> MissionSolution`) was established with zero Qt or GUI dependencies. Phase 7 defines the user experience, cartographic rendering, and 3D space environment that exposes this capability to space mission analysts, GNC engineers, and payload scientists without inducing cognitive overload.

This report summarizes the visual, ergonomic, architectural, and verification specifications prepared to accelerate the Codex Phase 7 implementation.

---

## 2. Current GUI Assessment

The existing v3 GUI (`src/stk_attitude_designer/ui/main_window.py`) was audited:
- **Calculation Flow**: Currently, `CalculationTask` in `main_window.py` executes `generate_solution()` and `analyze_adcs()`, returning `(solution, adcs_solution)`.
- **UI Architecture**: Features a Basic Mode / Advanced Mode toggle, a left control pane (`left_tabs`), central stacked plots, an auxiliary 3D CAD viewer (`viewer3d.py`), a bottom timeline strip (`timeline_widget.py`), and a playback controller bar.
- **State Machine**: Employs `SolutionState` (`NO_SOLUTION`, `CALCULATING`, `CURRENT`, `STALE`, `ERROR`), which dims stale plots and controls STK export actions.
- **Gap Identified**: The GUI has no knowledge of orbital propagation, WGS84 ground tracks, optical payload FOVs, or Forward Motion Compensation (FMC). In Phase 7, `CalculationTask` will invoke `pipeline.mission_pipeline.solve_mission()` and pass `MissionSolution` to the presentation layer.

---

## 3. Proposed Basic Analysis UX

Basic Analysis Mode is tailored for executive mission design and rapid assessment.

### 3.1 Mission Summary Card
Located above the central workspace, displaying permanent key indicators:
- **Orbit**: Altitude, inclination, and propagator type (e.g. `561 km Circular, 97.6° SSO, SGP4`).
- **Sensor**: Payload type and FOV (e.g. `Rectangular EO, FOV 1.5° × 0.5°, Swath 14.69 km`).
- **Attitude**: Programmed profile summary (e.g. `Roll Scan ±6.0° at 0.1 Hz`).
- **FMC Summary**: Mode and velocities:
  - Nominal: `7.04 km/s`
  - Desired: `2.11 km/s`
  - Achieved: `2.11 km/s` (Residual: `< 0.001 m/s`)
- **Feasibility Badges**: Geometry `[ PASS ]`, ADCS `[ PASS ]`, Combined FMC `[ PASS ]`.
- **Limiting Constraint**: Identifies exact hardware bottleneck (e.g. `RW-2 Torque — 0.029 Nm / 0.050 Nm (41.2% Margin)`).
- **Progressive Disclosure**: A `"View Details"` disclosure toggle expands raw TLE strings, classical orbital elements, mounting offsets, and per-wheel telemetry.

### 3.2 Basic Telemetry Plots
Four synchronized, clean curves: Attitude angles ($\phi, \theta, \psi$), Ground motion speeds ($v_{\text{nom}}, v_{\text{des}}, v_{\text{ach}}$), FMC effective slowdown $s_{\text{eff}}(t)$, and peak reaction wheel torque vs limit lines.

---

## 4. Proposed Advanced Analysis UX

To avoid 15 flat tabs and cluttered interfaces, Advanced Analysis establishes a **4-Domain Hierarchical Navigation** architecture:

```
Left Configuration Dock
├── [1] Attitude Program     (Maneuver list, Hold/Slew/Scan editor)
├── [2] Mission Geometry     (Orbit, Sensor Payload, FMC Law)
├── [3] Spacecraft & ADCS    (Mass, Inertia, Reaction Wheels, Limits)
└── [4] Mission Studies      (Optimization, Monte Carlo, Power Proxy)

Central Analysis Viewport
├── Tab A: 2D Ground View    (Equirectangular map, ground track, footprints)
├── Tab B: 3D Mission View   (WGS84 Earth, orbit polyline, optical frustum)
├── Tab C: Kinematics Plots  (Euler angles, rates p/q/r, accelerations)
├── Tab D: ADCS Telemetry    (Wheel torques, momentums, RPM, margins)
└── Tab E: Mission Metrics   (Diagnostics, events, numerical summary)
```

This structure preserves all v3 capabilities while grouping orbital, optical, and pointing inputs cleanly.

---

## 5. Orbit Configuration Panel

Implemented as `OrbitPanel` within `Mission Geometry`:
- **Source Toggle**: Radio buttons `[TLE / SGP4]` vs `[Keplerian Elements]`.
- **TLE Mode**: Line 1 and Line 2 inputs with real-time format and checksum validation. Automatic readout of NORAD ID, epoch, inclination, eccentricity, RAAN, perigee, and mean motion.
- **Keplerian Mode**: Clean numeric fields for $a, e, i, \Omega, \omega, M_0$ with strict physical guardrails ($a > 6378.137\text{ km}$, $e \in [0, 0.999]$, $i \in [0, 180^\circ]$).
- **1-Click Presets**: SSO 561 km (10:30 LTDN), SSO 705 km, ISS 410 km, Starlink 550 km, Molniya 63.4°, GEO 35786 km.

---

## 6. Sensor & Payload Panel

Implemented as `SensorPanel` within `Mission Geometry`:
- **Geometry Types**: Radio buttons `[Rectangular FOV]` vs `[Conical FOV]`.
  - Rectangular: Across-Track FOV ($\text{FOV}_x$) and Along-Track FOV ($\text{FOV}_y$) in degrees.
  - Conical: Cone Half-Angle ($\gamma$) and boundary ray count ($N \ge 16$).
- **Mounting & Boresight**:
  - Boresight fixed along $+Z_{\text{sensor}}$.
  - Extrinsic Euler YPR mounting rotation angles.
  - Body translation offset vector ($d_x, d_y, d_z$ in meters).
- **Live Optical Readouts**: Real-time calculation of across-track swath width ($W_{\text{cross}} = 14.69\text{ km}$) and along-track footprint length ($4.90\text{ km}$) at nadir.

---

## 7. Forward Motion Compensation (FMC) Panel

Implemented as `FMCPanel` within `Mission Geometry`:
- **Modes**: `[Off]`, `[Slowdown Factor]`, `[Ground Lock]`.
- **Slowdown Control**: Slider ($0 - 100\%$) and double spinbox ($0.0 - 1.0$) with live integration time multiplier readout ($3.33\times$ at $70\%$).
- **Window & Constraints**: Start time, end time, transition ramp ($t_{\text{ramp}}$), and max off-nadir angle limit ($\theta_{\max}$).
- **Diagnostics**: Nominal, desired, achieved ground speeds, and residual error ($< 0.001\text{ m/s}$).
- **Requested vs Maximum Feasible ($s_{\max}$)**:
  - An on-demand button `[ ⚡ Auto-Calculate s_max ]` evaluates actuator limits using the Phase 5 trade study and displays recommended $s_{\max}$ without overwriting the user's requested slider.
- **Actuator Feasibility Badges**: Geometry `[ PASS ]`, ADCS `[ PASS ]`, Combined `[ PASS ]`.
- **Limiting Constraint**: Shows limiting wheel ID, quantity, peak usage %, and occurrence time.

---

## 8. 2D Ground View Specification

Implemented as `GroundTrackMapWidget` using a native Matplotlib canvas:
- **Projection**: Equirectangular ($[-180^\circ, +180^\circ] \times [-90^\circ, +90^\circ]$).
- **100% Offline Autonomy**: Bundled Natural Earth vector coastlines (`coastlines_110m.npz`). Zero network requests or external tile servers.
- **Antimeridian Splitting Algorithm**: Detects $|\Delta \lambda| > 180^\circ$ and splits ground track lines and footprint polygons cleanly at $\pm 180^\circ$, eliminating horizontal cross-map streaks.
- **Dynamic Elements**: Sub-satellite point (yellow circle with direction arrow), past/future track polylines, instantaneous sensor footprint polygon (emerald green outline with translucent fill), and boresight crosshair.
- **Swath Trail**: Optional footprint accumulation ribbon with length selector (`Active Window`, `Past 30s`, `Full Mission`).
- **Toolbar**: `[ Fit Orbit ]`, `[ Fit Footprint ]`, `[ Global Map ]`, `[ Clear Trail ]`, and hover coordinate readouts.
- **Target Tracking Placeholder**: A subtle disabled `[ ⚑ Target / AOI ]` placeholder button clarifies that target catalogs are scheduled for future release.

---

## 9. 3D Mission View Specification

Implemented as `MissionViewer3D` upgrading `viewer3d.py` using PyVista / VTK:
- **Renderer**: Native desktop OpenGL (`QtInteractor`). No CesiumJS or WebEngine in Phase 7.
- **WGS84 Earth Globe**: Oblate ellipsoid with clean engineering slate/navy shading, vector coastline drape, equator ring, and 30° lat/lon grid.
- **3D Orbit Path**: Continuous polyline in ECEF coordinates.
- **Dynamic Satellite Pose**: 100 kg-class NewSpace satellite CAD model translated along orbit and oriented via composed attitude matrix $\mathbf{R}_{\text{final}}(t)$.
- **Optical Frustum**: 3D translucent cyan pyramid (rectangular) or cone (conical) terminating exactly on the WGS84 surface. Turns amber if rays miss Earth into deep space.
- **Ground Footprint Patch**: Conforming surface patch in bright emerald green.
- **Transform Caching**: Updates satellite pose via `actor.SetUserMatrix()` and frustum points in-place on a 5-point `vtkPolyData` for locked 60 FPS performance without mesh rebuilding.
- **6 Camera Presets**: `Earth Overview`, `Follow Satellite` (smooth chase camera without altering physics), `Orbit Plane`, `Nadir`, `Payload View`, `Spacecraft Close-up`.
- **Layer Toggles**: Earth, Orbit, Satellite, Frustum, Footprint (Default ON); Triads and RW vectors (Default OFF).

---

## 10. Timeline FMC Track Integration

The timeline widget (`timeline_widget.py`) adds a distinct horizontal **FMC overlay track** underneath Roll/Pitch/Yaw maneuver strips:
- Visualized as a tinted cyan bar with diagonal hatched transition ramps ($t_{\text{ramp}} = 3\text{ s}$).
- Demonstrates clearly that Roll scan continues undisturbed while along-track FMC pitch compensation slows forward ground motion.

---

## 11. State Machine Integration

The GUI strictly integrates with `SolutionState`:
- **`CURRENT`**: Green status badge (`✓ ALL CONSTRAINTS VALID`), crisp curves, STK export enabled.
- **`STALE`**: Triggered immediately upon editing any parameter. Previous curves and 3D view are dimmed ($\alpha = 0.5$), amber warning banner displayed, and STK export disabled.
- **`CALCULATING`**: Blue badge (`Recalculating…`), previous results dimmed.
- **`ERROR`**: Red badge (`✕ Invalid / calculation error`), actionable error message displayed.
- **Revision Safety**: Stale background worker results with outdated revision IDs are discarded.

---

## 12. Parameter Help Catalog Additions

Registered 20+ short, technically precise parameter help definitions (`ORB01–ORB08`, `SEN01–SEN06`, `FMC01–FMC08`) in `parameter_help.py` covering orbit types, TLE fields, Keplerian elements, FOVs, mounting offsets, FMC slowdown, ground lock, and actuator margins.

---

## 13. Documentation Wiki Updates

Added **Part 8: v4 Mission Geometry, Sensors & FMC** to `docs/wiki/` comprising 7 comprehensive chapters:
- `27_orbit_propagation.md`
- `28_mission_geometry.md`
- `29_sensor_model.md`
- `30_ground_footprint.md`
- `31_fmc.md`
- `32_2d_ground_view.md`
- `33_3d_mission_view.md`

Updated `docs/wiki/index.md` and `mkdocs.yml`. Verified with `python -m mkdocs build --strict` (0 errors, 0 warnings, clean pass in 1.16s).

---

## 14. Testing Strategy

Formulated an automated test matrix covering:
- Presentation model formatting and badge mapping.
- Orbit panel mode switching and TLE validation.
- Sensor panel FOV updates and mounting offsets.
- FMC panel slider synchronization and trade study execution.
- 2D map offline loading, antimeridian splitting, and footprint updates.
- 3D view transform caching and camera preset updates.
- State machine transitions and stale worker rejection.
- Responsive layout smoke tests at $1366 \times 768$ and $1920 \times 1080$.
- Zero scientific recalculations on camera navigation or map panning.

---

## 15. Manual Acceptance Workflows

Detailed 6 definitive manual test workflows in `docs/design_v4/24_phase7_gui_test_plan.md`:
- **Workflow A**: Nominal SSO 561 km pass with Roll scan $\pm 6^\circ$ and FMC Off.
- **Workflow B**: FMC Slowdown 70% reducing along-track speed to $2.11\text{ km/s}$ while preserving Roll scan amplitude.
- **Workflow C**: FMC Ground Lock holding footprint stationary on Earth surface ($v = 0.00\text{ m/s}$).
- **Workflow D**: Actuator undersizing properly displaying Geometry `PASS` and ADCS `FAIL`.
- **Workflow E**: Basic $\leftrightarrow$ Advanced mode parameter synchronization.
- **Workflow F**: Interactive timeline scrubbing across 60 seconds at 60 FPS without memory leaks.

---

## 16. Risks & Mitigations

1. **Antimeridian Wrapping**: Naive plotting causes horizontal streaks. *Mitigated by explicit line/polygon splitting at $\pm 180^\circ$.*
2. **GPU Performance Stuttering**: Recreating meshes during scrubbing drops framerate. *Mitigated by updating satellite pose via `actor.SetUserMatrix()` and frustum points in-place.*
3. **Silent Overwrite of Slowdown**: Auto-calculating $s_{\max}$ could confuse users. *Mitigated by displaying $s_{\max}$ in a distinct label without modifying requested slider.*
4. **Internet Dependency**: Reliance on web map tiles fails in air-gapped environments. *Mitigated by embedding vector coastlines in `coastlines_110m.npz`.*

---

## 17. Files Created / Modified in Specification Phase

### Specification Documents Created in `docs/design_v4/`:
1. `21_phase7_ui_spec.md` (UI/UX architecture, Basic/Advanced, panels, wireframes, help dictionary).
2. `22_2d_map_visual_spec.md` (2D Ground View specification, antimeridian splitting, offline styling).
3. `23_3d_mission_view_spec.md` (3D Mission View specification, WGS84 globe, optical frustum, camera presets).
4. `24_phase7_gui_test_plan.md` (Automated test matrix and manual acceptance protocols).
5. `25_phase7_codex_prompt.md` (Master Codex prompt for Phase 7 implementation).
6. `phase7_preparation_report.md` (This comprehensive preparation and architecture report).

### Wiki Chapters Created in `docs/wiki/`:
1. `27_orbit_propagation.md`
2. `28_mission_geometry.md`
3. `29_sensor_model.md`
4. `30_ground_footprint.md`
5. `31_fmc.md`
6. `32_2d_ground_view.md`
7. `33_3d_mission_view.md`
8. Updated `index.md` and `mkdocs.yml` (clean build validated).

---

## 18. Final Codex Prompt Path

The master implementation prompt for Codex is authored and certified in:
```
docs/design_v4/25_phase7_codex_prompt.md
```
Codex can ingest this single file and implement all Phase 7 GUI, 2D map, and 3D mission view capabilities with zero ambiguity.
