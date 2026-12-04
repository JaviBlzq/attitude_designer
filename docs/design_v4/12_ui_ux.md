# 12 — UI/UX Architecture & User Workflows

## 1. Design Philosophy & Ergonomics

`STK Attitude Designer v4.0` bridges the gap between mission analysis (astrodynamics, orbits, sensor coverage) and spacecraft engineering (attitude kinematics, reaction wheel dynamics, feasibility).

The interface follows these core tenets:
1. **Zero Clutter, Progressive Disclosure**: Simple defaults out of the box; advanced parameters revealed on demand.
2. **Dual Workflow Paradigm**:
   - **Basic Mode**: Rapid mission assessment. Select an orbit preset (e.g. SSO 561 km), a sensor preset (e.g. High-Res Pushbroom), toggle FMC (e.g. 70% Slowdown), and immediately view 3D orbit, 2D ground track, and feasibility badge.
   - **Advanced Mode**: Detailed timeline segment programming, 4-wheel pyramid actuator sizing, Monte Carlo robustness sweeps, and fine-grained optimization.
3. **Synchronized Multi-Modal Feedback**: Any change in orbit, attitude, or FMC instantly updates the 3D globe, 2D map, kinematic plots, and ADCS margin telemetry.
4. **Dark Aerospace Aesthetics**: High-contrast, clean typography, dark theme (`#0f131a` canvas, `#1e2430` panels, `#58a6ff` primary accents), compliant with PySide6 Qt standards.

---

## 2. Main Window Layout Architecture

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────┐
│ Menu Bar: File | Edit | Orbit | Sensor | Attitude | ADCS | Export | Help                         │
├───────────────────────┬──────────────────────────────────────────────────────────────────────────┤
│ LEFT CONTROL DOCK     │ CENTRAL WORKSPACE (Tabbed / Dual-Pane View)                             │
│ ┌───────────────────┐ │ ┌──────────────────┬──────────────────┬─────────────────┬──────────────┐ │
│ │ 1. Orbit Panel    │ │ │ 3D Mission View  │ 2D Ground Track  │ Attitude Plots  │ ADCS Margins │ │
│ │  - Preset / TLE   │ │ ├──────────────────┴──────────────────┴─────────────────┴──────────────┤ │
│ │  - Keplerian      │ │ │                                                                      │ │
│ ├───────────────────┤ │ │                                                                      │ │
│ │ 2. Sensor Panel   │ │ │               [ Interactive 3D Globe / 2D Map /                      │ │
│ │  - Geometry / FOV │ │ │                 Multi-axis Kinematic Telemetry ]                     │ │
│ │  - Mounting Angles│ │ │                                                                      │ │
│ ├───────────────────┤ │ │                                                                      │ │
│ │ 3. Attitude & FMC │ │ │                                                                      │ │
│ │  - Prog. Profile  │ │ │                                                                      │ │
│ │  - FMC Mode & s   │ │ │                                                                      │ │
│ │  - [Check Margins]│ │ │                                                                      │ │
│ ├───────────────────┤ │ └──────────────────────────────────────────────────────────────────────┘ │
│ │ ADCS Summary Card │ │ BOTTOM PLAYBACK & TELEMETRY STRIP                                        │
│ │ [FEASIBLE - 34%]  │ │ [ ▶ Play ] [ ■ ] [ 1x ▼ ]  ───●──────────────────────────  14.2s / 60.0s │
│ └───────────────────┘ │ Longitude: -45.2° | Latitude: +12.4° | Slant Range: 562.1 km | FMC: 70%│
└───────────────────────┴──────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Left Control Dock Panels

### 3.1 Orbit Configuration Panel
- **Source Mode Selector**:
  - `Two-Line Element (TLE)`: Multiline text editor with live format validation (character count, checksum calculation, epoch parsing).
  - `Keplerian Elements`: Clean input fields:
    - Semi-major axis $a$ [km] (or direct altitude $h$ [km] for circular orbits).
    - Eccentricity $e$ (slider/input $[0.0, 0.95]$ with hyperbolic guardrail).
    - Inclination $i$ [deg] ($[0^\circ, 180^\circ]$).
    - RAAN $\Omega$ [deg] ($[0^\circ, 360^\circ]$).
    - Argument of Perigee $\omega$ [deg] ($[0^\circ, 360^\circ]$).
    - True Anomaly $\nu_0$ or Mean Anomaly $M_0$ [deg].
- **Mission Orbit Presets (1-Click Dropdown)**:
  - `SSO 561 km (10:30 LTDN)` (Sun-synchronous, inclination $97.6^\circ$).
  - `SSO 705 km (Landsat / Sentinel-2)` ($98.2^\circ$).
  - `ISS Orbit 410 km (51.6°)` ($e \approx 0.0005$).
  - `Starlink VLEO 550 km (53.0°)`.
  - `Molniya Orbit 63.4° (High Eccentricity)`.
  - `Geostationary Equatorial (GEO 35,786 km)`.
- **Propagation Parameters**:
  - Start Epoch: UTC Date-Time picker (`QDateTimeEdit`).
  - Duration: Numeric spinbox with unit selector (Minutes, Hours, Orbits). Default: `60.0 s` (detailed pass) or `95.0 min` (1 complete orbit).
  - Step Size $\Delta t$: `0.05 s`, `0.1 s`, `0.5 s`, `1.0 s`.

### 3.2 Sensor & Payload Panel
- **Sensor Profile Preset Dropdown**:
  - `High-Resolution Pushbroom (1.5° x 0.5°)`
  - `Wide-Swath Multispectral (15.0° x 1.0°)`
  - `Square Framing Camera (5.0° x 5.0°)`
  - `Conical Radiometer (Half-cone 10.0°)`
- **Geometry Definition**:
  - Type: Radio buttons `[Rectangular]` / `[Conical]`.
  - Rectangular: Across-track FOV $\text{FOV}_x$ [deg], Along-track FOV $\text{FOV}_y$ [deg].
  - Conical: Half-cone angle $\gamma$ [deg].
- **Mounting Orientation & Offsets**:
  - Collapsible group:
    - Mounting Roll $\alpha_x$ [deg], Pitch $\alpha_y$ [deg], Yaw $\alpha_z$ [deg].
    - Body offset translation $(d_x, d_y, d_z)$ [m].
- **Real-Time Ground Dimensions**:
  - Live calculated readouts: `Swath Width: 14.69 km` | `Footprint Length: 4.90 km` (at current altitude).

### 3.3 Attitude & FMC Panel
- **Programmed Baseline Attitude**:
  - Select existing attitude program (Hold, Slew, Roll Pendulum Scan $\pm 6^\circ$, Timeline).
- **Forward Motion Compensation (FMC) Controls**:
  - **FMC Enable Toggle Checkbox**: Master switch.
  - **FMC Mode Selector**:
    - `[Off]` ($s = 0.0$)
    - `[Slowdown Factor]` ($0 < s < 1$)
    - `[Ground Lock]` ($s = 1.0$)
  - **Slowdown Factor Slider & Spinbox**:
    - Range: $0.00$ to $1.00$ (step $0.01$).
    - Dynamic label: `"70% Slowdown → Ground speed reduced to 30% (2.1 km/s)"`.
  - **FMC Execution Window**:
    - Start Time $t_{\text{start}}$ [s], End Time $t_{\text{end}}$ [s].
    - Transition Ramp $t_{\text{ramp}}$ [s] (default: $3.0\text{ s}$).
  - **Off-Nadir Safety Limit**:
    - Max allowable pitch angle: Spinbox (default: $30.0^\circ$).
  - **Action Buttons**:
    - `[ Auto-Optimize Slowdown (s_max) ]`: Runs bisection feasibility search and sets $s$ to the maximum value that maintains $>15\%$ actuator margin.
    - `[ Recompute Profile & Telemetry ]`: Triggers fast background solve.

### 3.4 ADCS Feasibility Summary Card (Live Status)
Located prominently at the bottom of the left dock:
- **Status Badge**:
  - `[ FEASIBLE ]` (Bold Green `#238636` background)
  - `[ MARGINAL ]` (Bold Yellow/Amber `#d29922` background)
  - `[ INFEASIBLE ]` (Bold Red `#da3633` background)
- **Telemetry Indicators**:
  - Min Torque Margin: `42.5%`
  - Min Momentum Margin: `28.1%`
  - Min RPM Margin: `55.0%`
  - Limiting Factor: `"Wheel 2 Momentum Storage"`
  - Usable Science Duration: `24.0 s`

---

## 4. Central Workspace Tabs

1. **3D Mission View (PyVista)**:
   - Full 3D rendering of WGS84 Earth globe, orbit trajectory polyline, satellite body, and glowing translucent optical frustum projecting to the ground footprint.
   - Camera toolbar: `[Chase Sat]`, `[Top Nadir]`, `[Global Earth]`, `[Reset View]`.
2. **2D Ground Track & Swath Map (Matplotlib)**:
   - Global equirectangular map with offline Natural Earth coastlines.
   - Ground track line of the Sub-Satellite Point with direction arrows.
   - Current footprint polygon (green boundary).
   - Accumulated swath ribbon (semi-transparent cyan).
   - Antimeridian crossing handling without horizontal line artifacts.
3. **Attitude & Kinematics Plots**:
   - 3-row stacked plots sharing time axis:
     - Row 1: Euler Angles (Roll $\phi$, Pitch $\theta$, Yaw $\psi$) [deg].
     - Row 2: Body Angular Velocities ($p, q, r$) [deg/s].
     - Row 3: Body Angular Accelerations ($\dot{p}, \dot{q}, \dot{r}$) [deg/s²].
   - Visual shading of the active FMC window ($[t_{\text{start}}, t_{\text{end}}]$) in light blue tint.
4. **ADCS Actuator Telemetry Plots**:
   - Stacked plots for Reaction Wheels:
     - Row 1: Individual Wheel Torques $\tau_{w, j}(t)$ with dashed $\pm \tau_{\max}$ threshold lines.
     - Row 2: Wheel Angular Momentum $h_{w, j}(t)$ with $\pm h_{\max}$ lines.
     - Row 3: Wheel Rotor Speed $\Omega_{w, j}(t)$ [RPM] with $\pm \Omega_{\max}$ lines.
     - Row 4: Dynamic Margin Percentages $M(t)$ [%].

---

## 5. Bottom Playback & Telemetry Strip

- **Playback Controls**:
  - `[⏮ Start]`, `[◀ Step Back]`, `[▶ Play / ⏸ Pause]`, `[Step Fwd ▶]`, `[End ⏭]`.
  - Speed Dropdown: `0.5x`, `1x`, `2x`, `5x`, `10x`, `25x`, `50x`.
- **Scrubbing Slider**:
  - Smooth interactive time scrubber with colored timeline segments:
    - Grey: Hold / Nominal.
    - Blue: Active FMC Window.
    - Amber/Red: High-Torque or Low-Margin Warning periods.
- **Status Readouts**:
  - Time: `t = 22.4 s / 60.0 s`
  - Position: `Lat: +38.45° | Lon: -105.12° | Alt: 561.4 km`
  - Ground Speed: `v_ground = 2.10 km/s (Nominal: 7.02 km/s, 70% Slowdown)`
  - Off-Nadir Angle: `η = 14.8°`

---

## 6. Dialogs & Export Interfaces

1. **STK 13 Attitude File (`.a`) Export Dialog**:
   - Configurable sampling interval ($\Delta t$).
   - Header metadata (Scenario Epoch, Spacecraft Name, Coordinate Frame: `VVLH` or `Inertial`).
   - Sequence format: Quaternions or Euler Angles (3-2-1 / 1-2-3).
2. **Mission Ephemeris (`.e`) Export Dialog**:
   - Standard STK ephemeris format containing $(x, y, z, \dot{x}, \dot{y}, \dot{z})$ in TEME or ECEF.
3. **Mission Analysis PDF/Markdown Report Generator**:
   - Comprehensive automated summary containing:
     - Orbit definition and ground track summary.
     - Sensor parameters, swath width, and total imaged surface area ($\text{km}^2$).
     - FMC configuration and ground velocity reduction verification.
     - ADCS actuator margin tables, peak torques, and power/momentum consumption.

---

## 7. Usability & Validation Benchmarks

| UX Requirement | User Action | Expected Response Time |
|:---|:---|:---|
| **Preset Switching** | Change from SSO to ISS preset | Orbit, ground track, and 3D scene recomputed in $< 150\text{ ms}$ |
| **FMC Slider Drag** | Drag slowdown slider from $0.5$ to $0.8$ | Instant update of ground velocity text and kinematic preview in $< 50\text{ ms}$ |
| **Interactive Playback** | Press Play at $5\times$ speed | Smooth 60 FPS animation across 2D map, 3D globe, and plot scrubbers |
| **Auto-Optimize Click** | Click `[Auto-Calculate s_max]` | Bisection solve completes and sets slider with status badge in $< 500\text{ ms}$ |
| **Export Verification** | Click `Export STK .a` | Generates valid STK 13 formatted file verified against STK syntax specifications |

