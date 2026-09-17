# 24 — Phase 7 GUI, Visualization & Acceptance Test Plan

## 1. Overview & Verification Strategy

This test plan provides Codex with the complete testing matrix to validate **Phase 7: GUI Panels, 2D Basemap & 3D Mission View**.

The verification protocol is structured into two complementary tracks:
1. **Automated GUI & Unit Suite (`pytest tests/gui/`)**: Programmatically validates widget behavior, signal propagation, presentation models, state machine transitions, antimeridian splitting, and headless rendering using `pytest-qt`.
2. **Manual Acceptance Protocol (Workflows A–F)**: 6 end-to-end interactive workflows verifying user experience, responsive layouts, and visual synchronization.

---

## 2. Automated Test Matrix for Codex

All automated GUI tests reside under `tests/gui/` and run without a physical display using `QT_QPA_PLATFORM=offscreen`.

### 2.1 Presentation Model & Data Formatting (`test_mission_presentation_model.py`)
- `test_presentation_model_formats_nominal_and_achieved_speeds()`:
  - Input: `MissionSolution` from 561 km SSO acceptance pass.
  - Asserts: `nominal_speed_str == "7.04 km/s"`, `desired_speed_str == "2.11 km/s"`, `achieved_speed_str == "2.11 km/s"`, `residual_str == "0.000 m/s"`.
- `test_presentation_model_maps_tri_state_badges()`:
  - Validates badge color and text for all permutations of `(geometry_status, adcs_status, fmc_status)`:
    - `(PASS, PASS, PASS)` $\implies$ `#10b981`, `"ALL PASS"`
    - `(PASS, FAIL, FAIL)` $\implies$ `#ef4444`, `"ADCS LIMIT EXCEEDED"`
    - `(PASS, WARNING, WARNING)` $\implies$ `#f59e0b`, `"MARGIN WARNING"`
- `test_presentation_model_stale_worker_rejection()`:
  - Solution with `revision_id = "rev-1"` rejected when current window revision is `"rev-2"`.

### 2.2 Orbit Panel GUI (`test_orbit_panel_gui.py`)
- `test_orbit_panel_mode_toggle()`:
  - Toggling radio buttons `[TLE]` $\leftrightarrow$ `[Keplerian]` toggles visibility of respective sub-forms.
- `test_orbit_panel_tle_validation_and_parsing()`:
  - Inputting valid 69-char Sentinel-2A TLE lines updates parsed labels: `NORAD: 40697`, `Inc: 98.57°`, `Ecc: 0.000120`. Checkmark displays green.
  - Corrupting checksum displays red warning badge: `"Line 2 checksum mismatch"` and emits `valid_changed(False)`.
- `test_orbit_panel_keplerian_guardrails()`:
  - Inputting $a = 6000\text{ km}$ ($< R_\oplus$) triggers red validation error: `"Semi-major axis must exceed 6378.137 km"`.
  - Inputting $e = 1.05$ triggers `"Eccentricity must be elliptic [0, 1)"`.
- `test_orbit_panel_preset_selection()`:
  - Selecting preset `"ISS Orbit (410 km, 51.6°)"` populates parameters and marks project dirty.

### 2.3 Sensor Panel GUI (`test_sensor_panel_gui.py`)
- `test_sensor_panel_geometry_type_switch()`:
  - Switching to `Conical` hides rectangular FOV fields and displays Cone Half-Angle slider.
- `test_sensor_panel_swath_width_readout()`:
  - At $h = 561\text{ km}$, rectangular $\text{FOV}_x = 1.5^\circ \implies$ swath label displays `"14.69 km"`.
- `test_sensor_panel_mounting_offsets()`:
  - Changing Yaw/Pitch/Roll updates `project.sensor.mount_*_deg` without altering boresight $+Z$.

### 2.4 FMC Panel GUI (`test_fmc_panel_gui.py`)
- `test_fmc_panel_mode_selection()`:
  - Selecting `Off` disables slowdown slider and window fields.
  - Selecting `Ground Lock` sets effective target slowdown to $1.0$ and displays `"Stationary Ground Intercept"`.
- `test_fmc_panel_slowdown_slider_sync()`:
  - Moving slider to $70\%$ updates spinbox to `0.70` and label to `"Ground speed: 30.0% of nominal"`.
- `test_fmc_panel_auto_calculate_s_max()`:
  - Clicking `[ ⚡ Auto-Calculate s_max ]` launches background trade study and updates `s_max` label to `"74.5%"` without overwriting requested slider ($70\%$).
- `test_fmc_panel_limiting_constraint_display()`:
  - Displays `"RW-2 Torque — 0.029 Nm / 0.050 Nm (41.2% Margin)"`.

### 2.5 2D Ground Map Widget (`test_map_2d_widget.py`)
- `test_map_2d_offline_loading()`:
  - Canvas initializes without internet requests, loading `coastlines_110m.npz`.
- `test_map_2d_antimeridian_splitting()`:
  - Ground track crossing from $+179.5^\circ$ to $-179.5^\circ$ is split into two line segments; zero horizontal cross-map streaks exist.
- `test_map_2d_footprint_polygon_update()`:
  - Updating playback time updates footprint patch coordinates.
- `test_map_2d_fit_orbit_and_footprint()`:
  - Clicking `[ Fit Orbit ]` sets axes limits to orbit bounding box.
  - Clicking `[ Fit Footprint ]` sets axes limits to local $200\text{ km}$ box.

### 2.6 3D Mission View GUI (`test_view_3d_gui.py`)
- `test_view_3d_transform_update_performance()`:
  - Scrubbing time updates satellite actor matrix via `SetUserMatrix()` without creating new actor meshes.
- `test_view_3d_camera_presets()`:
  - Selecting `"Follow Satellite"` moves camera focal point to satellite ECEF position.
- `test_view_3d_layer_toggles()`:
  - Toggling `[ Orbit ]` hides/shows orbit polyline actor.

### 2.7 State Machine & Concurrency (`test_state_machine_gui.py`)
- `test_edits_mark_state_stale()`:
  - Editing an orbit parameter transitions `SolutionState` to `STALE`, dims previous plots, and disables STK export button.
- `test_recalculation_success_marks_state_current()`:
  - Completion of `solve_mission()` transitions state to `CURRENT`, enables STK export, and brightens curves.
- `test_no_recalculation_on_camera_navigation()`:
  - Panning 2D map or rotating 3D globe does NOT trigger `CalculationTask` or increment request ID.

### 2.8 Responsive Layout & Resolution Tests (`test_responsive_layout_gui.py`)
- `test_laptop_resolution_1366x768()`:
  - Window resizes to $1366 \times 768$; tabbed workspace active; zero widget overlap.
- `test_desktop_resolution_1920x1080()`:
  - Window resizes to $1920 \times 1080$; dual viewports display cleanly.

---

## 3. Manual Acceptance Protocols (Workflows A–F)

These 6 interactive workflows must be executed manually by the engineer before certifying the release.

### Workflow A: Nominal Mission Baseline Playback
1. Open application.
2. Select Orbit: Keplerian SSO $561\text{ km}$ ($i = 97.6^\circ$).
3. Select Sensor: Rectangular Pushbroom ($1.5^\circ \times 0.5^\circ$).
4. Program Attitude: Roll Sinusoidal Scan $\pm 6.0^\circ$ ($0.1\text{ Hz}$), duration $60\text{ s}$.
5. FMC Mode: `Off`.
6. Press `[ ▶ Play ]`.
7. **Verification**:
   - 3D view shows satellite moving along orbit with sensor frustum sweeping cross-track on Earth.
   - 2D map shows footprint advancing at nominal speed $\approx 7.04\text{ km/s}$.
   - Feasibility displays `[ ALL PASS ]`.

### Workflow B: FMC Slowdown 70% Verification
1. From Workflow A, enable FMC: Mode `Slowdown Factor`, $s = 0.70$, window $t \in [15\text{ s}, 45\text{ s}]$, ramp $t_{\text{ramp}} = 3.0\text{ s}$.
2. Press `[ ▶ Play ]`.
3. **Verification**:
   - At $t = 15\text{ s}$, footprint along-track forward progress visibly slows down to $2.11\text{ km/s}$ ($30\%$ of nominal).
   - In 2D map, the satellite marker flies ahead while the footprint lags behind.
   - Cross-track Roll scan ($\pm 6.0^\circ$) is fully preserved during slowdown.
   - Ground motion plot shows achieved velocity matching desired velocity to $< 0.001\text{ m/s}$.

### Workflow C: FMC Ground Lock Verification
1. Switch FMC Mode to `Ground Lock` ($s = 1.0$), window $t \in [10\text{ s}, 30\text{ s}]$.
2. Press `[ ▶ Play ]` or scrub to $t = 15\text{ s}$.
3. **Verification**:
   - In both 2D map and 3D view, the footprint polygon remains **strictly stationary** on the initial ground intercept point.
   - Ground velocity drops to $0.00\text{ m/s}$.
   - Boresight pivots backward as satellite passes overhead.
   - Status bar displays `Ground Speed: 0.000 km/s`.

### Workflow D: Actuator Undersizing & Saturation Detection
1. In Spacecraft / ADCS tab, configure Reaction Wheels: 4-wheel pyramid with small motors ($\tau_{\max} = 0.020\text{ N}\cdot\text{m}$).
2. Trigger FMC Slowdown 70% with $I_{xx} = 4.0\text{ kg}\cdot\text{m}^2$.
3. **Verification**:
   - Geometry badge displays `[ PASS ]`.
   - ADCS badge displays `[ FAIL ]` in bold red.
   - Status button shows `"✕ 1 Violation"`.
   - Limiting constraint card indicates `"RW-2 Motor Torque Saturation (167.8% usage)"`.
   - STK export button is disabled with explanatory tooltip.

### Workflow E: Mode Switching & Parameter Synchronization
1. Start in Basic Mode; note mission summary card readouts.
2. Toggle toolbar to Advanced Mode.
3. In `Mission Geometry -> Orbit`, modify orbit altitude from $561\text{ km}$ to $705\text{ km}$.
4. Switch back to Basic Mode.
5. **Verification**:
   - Basic Mission Summary card updates immediately to reflect `"705 km Circular"`.
   - Swath width recalculates to $\approx 18.45\text{ km}$.
   - All plots and maps update without desynchronization.

### Workflow F: Interactive Timeline Scrubbing Stress Test
1. Load 60-second mission with active FMC and Roll scan.
2. Rapidly drag playback slider back and forth between $t = 0\text{ s}$ and $t = 60\text{ s}$.
3. **Verification**:
   - 2D map satellite marker, 3D satellite model, 3D optical frustum, plot cursor lines, and ADCS telemetry update synchronously in real-time.
   - Framerate stays fluid ($\ge 40\text{ FPS}$).
   - Zero memory leaks, zero application freezing, zero recursive repaint errors in logs.
