# 21 — Phase 7 UI/UX Architecture & Control Specifications

## 1. Executive Vision & Design Philosophy

`STK Attitude Designer v4` expands from a standalone attitude maneuver sequencer into a preliminary **Space Mission Geometry + Attitude + ADCS + Sensor Analysis Tool**.

The fundamental UX challenge is **cognitive load management**: an aerospace engineer, mission analyst, or operator must immediately understand:
1. *Where is the satellite?* (Sub-satellite ground track and 3D orbit position).
2. *What is the payload observing?* (Projected WGS84 ground footprint, swath width, off-nadir angle).
3. *What is the Forward Motion Compensation (FMC) doing?* (Nominal vs desired vs achieved ground speed).
4. *Can the ADCS execute this maneuver?* (Reaction wheel torque, momentum, and speed margins; limiting component).

### 1.1 Strict Decoupling: Presentation vs Scientific Computation
The GUI layer **never computes science**. Astrodynamics, quadratic ray-tracing, Bowring geodetics, FMC vector pointing laws, and ADCS inverse dynamics are evaluated strictly in the background via `MissionPipeline.solve()`, returning an immutable `MissionSolution`.

```
                  ┌─────────────────────────────────────┐
                  │          MissionSolution            │
                  │ (Immutable, Revision & Request ID)  │
                  └──────────────────┬──────────────────┘
                                     │
                                     ▼
                  ┌─────────────────────────────────────┐
                  │       MissionPresentationModel      │
                  │   (Formats, Units, Caches, Clamps)  │
                  └──────────────────┬──────────────────┘
                                     │
         ┌───────────────────────────┼───────────────────────────┐
         │                           │                           │
         ▼                           ▼                           ▼
┌──────────────────┐       ┌──────────────────┐        ┌──────────────────┐
│  Status Badges   │       │  2D Ground View  │        │ 3D Mission View  │
│  & Metric Cards  │       │ (Matplotlib Map) │        │  (PyVista Scene) │
└──────────────────┘       └──────────────────┘        └──────────────────┘
```

Interactive camera navigation, zoom, pan, map dragging, layer toggles, and time scrubbing **never trigger scientific recalculations**.

---

## 2. Basic Analysis Mode Evolution

In **Basic Analysis Mode**, the user designs or verifies a mission pass in seconds without wading through dozens of actuator equations.

### 2.1 The Unified Mission Summary Card
Positioned prominently in the central-left area, the **Mission Summary Card** displays high-level readouts formatted for immediate clarity:

```
┌────────────────────────────────────────────────────────────────────────┐
│ MISSION SUMMARY · SSO 561 km (10:30 LTDN)                              │
├───────────────────┬───────────────────┬────────────────────────────────┤
│ ORBIT             │ SENSOR            │ ATTITUDE                       │
│ 561 km Circular   │ Rectangular EO    │ Roll Scan ±6.0° (0.1 Hz)       │
│ Inclination: 97.6°│ FOV: 1.5° × 0.5°  │ Boresight: +Z Nadir            │
│ Propagator: SGP4  │ Swath: 14.69 km   │ Slew Mode: Continuous          │
├───────────────────┴───────────────────┴────────────────────────────────┤
│ FORWARD MOTION COMPENSATION (FMC)                                      │
│ Mode: Slowdown Factor (70.0%)         Window: 15.0 s — 45.0 s (Ramp 3s)│
│ Ground Speed: Nominal 7.04 km/s ──► Desired 2.11 km/s ──► Achieved 2.11 km/s │
│ Residual Error: < 0.001 m/s          Off-Nadir Pitch: -0.56°/s         │
├────────────────────────────────────────────────────────────────────────┤
│ FEASIBILITY STATUS                                                     │
│ Geometry: [ PASS ]     ADCS: [ PASS ]     FMC Combined: [ PASS ]       │
│ Worst Margin: 41.2% (Torque) ── Limiting: RW-2 Motor Torque (0.029 Nm) │
└────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Permanent vs Collapsible Readouts ("View Details")
- **Permanently Visible in Basic**:
  - Orbit type & altitude
  - Sensor geometry type & FOV angles
  - Programmed attitude summary
  - FMC mode & requested slowdown percentage
  - Nominal vs achieved ground speed
  - Tri-state feasibility badges (`PASS` / `WARNING` / `FAIL`)
  - Limiting actuator constraint & worst margin
- **Collapsible via "View Details" Disclosure**:
  - TLE Two-Line Element raw strings
  - Full Keplerian classical orbital elements ($a, e, i, \Omega, \omega, M_0$)
  - Exact sensor mounting translation offset ($d_x, d_y, d_z$) and mounting rotation angles
  - Per-wheel detailed torque, momentum, and RPM tables
  - Bisection trade-study parameters ($s_{\max}$ search resolution and evaluation count)

### 2.3 Primary Basic Plots
Basic Analysis features 4 synchronized, clean 2D telemetry curves sharing the mission timeline:
1. **Attitude Angles ($\phi, \theta, \psi$)** [deg]: Visualizes the Roll scan ($\pm 6^\circ$) and the FMC pitch-back slope ($\approx -0.56^\circ/\text{s}$).
2. **Ground Motion Velocities** [km/s]: Nominal footprint speed (grey dashed, $\approx 7.04\text{ km/s}$), Desired speed (blue dotted, $2.11\text{ km/s}$), and Achieved speed (solid green, $2.11\text{ km/s}$).
3. **FMC Slowdown Profile** [-]: Effective slowdown factor $s_{\text{eff}}(t)$ demonstrating quintic $C^2$ ramp entry, hold, and recovery.
4. **ADCS Actuator Torque Demand** [$\text{mN}\cdot\text{m}$]: Peak wheel torque vs hardware limits ($\pm \tau_{\max}$).

---

## 3. Advanced Analysis Navigation Architecture

To prevent navigation clutter and avoid 15 flat tabs, Advanced Analysis introduces a **4-Domain Hierarchical Navigation** structure:

```
ADVANCED ANALYSIS WORKSPACE
├─ LEFT CONFIGURATION DOCK (Tabbed)
│   ├─ [1] Attitude Program     (Maneuver list, Hold/Slew/Scan editor)
│   ├─ [2] Mission Geometry     (Orbit, Sensor Payload, FMC Law)
│   ├─ [3] Spacecraft & ADCS    (Mass, Inertia, Reaction Wheels, Limits)
│   └─ [4] Mission Studies      (Optimization, Monte Carlo, Power Proxy)
│
└─ CENTRAL ANALYSIS VIEWPORT (Tabbed / Split)
    ├─ Tab A: 2D Ground View    (Equirectangular map, ground track, footprints)
    ├─ Tab B: 3D Mission View   (WGS84 Earth, orbit polyline, optical frustum)
    ├─ Tab C: Kinematics Plots  (Euler angles, rates p/q/r, accelerations)
    ├─ Tab D: ADCS Telemetry    (Wheel torques, momentums, RPM, margins)
    └─ Tab E: Mission Metrics   (Diagnostics, events, numerical summary)
```

### 3.1 Justification for Grouping
- **Consolidation**: Grouping Orbit, Sensor, and FMC under `Mission Geometry` keeps orbital/geospatial inputs together.
- **Backward Compatibility**: Existing `Attitude Program` and `Spacecraft & ADCS` panels remain functionally identical to v3.
- **Laptop Friendliness**: The 4-tab configuration dock fits comfortably on 768px vertical resolution displays without scrolling overflow.

---

## 4. Orbit Configuration Panel (`OrbitPanel`)

Located within the `Mission Geometry` dock tab:

```
┌────────────────────────────────────────────────────────────────────────┐
│ ORBIT CONFIGURATION                                                    │
├────────────────────────────────────────────────────────────────────────┤
│ Orbit Source:   (●) TLE / SGP4          (○) Keplerian Elements         │
├────────────────────────────────────────────────────────────────────────┤
│ [ TLE / SGP4 Mode ]                                                    │
│ Preset: [ SSO 561 km (10:30 LTDN)                               ▼ ]    │
│ Satellite Name: [ SENTINEL-2A                                        ] │
│ Line 1: [ 1 40697U 15028A   23264.50000000  .00000120  00000-0 ...  ] │
│ Line 2: [ 2 40697  98.5680 215.1240 0001200  85.2300 274.9100 ...  ] │
│                                                                        │
│ Parsed Orbit Data:                                                     │
│ NORAD Cat ID: 40697         Epoch: 2026-09-17 12:00:00 UTC             │
│ Inclination: 98.57°         Eccentricity: 0.000120                     │
│ RAAN: 215.12°               Arg of Perigee: 85.23°                     │
│ Mean Motion: 14.30 rev/day  Period: 100.7 min                          │
├────────────────────────────────────────────────────────────────────────┤
│ [ Keplerian Mode ] (When selected)                                     │
│ Epoch (UTC): [ 2026-09-17 12:00:00 UTC                            📅 ] │
│ Semi-major Axis: [ 6939.137 ] km    Altitude (h): [ 561.000 ] km       │
│ Eccentricity:    [ 0.000100 ]       Inclination:  [ 97.6000 ] deg      │
│ RAAN (Ω):        [ 120.0000 ] deg   Arg Perigee:  [ 0.00000 ] deg      │
│ Mean Anomaly:    [ 0.000000 ] deg   Central Body: [ Earth (WGS84) ]    │
└────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Real-Time Validation & User Feedback
- **TLE Validation**: Line length (must be 69 chars), format checksums, and catalog ID matching across Line 1 and Line 2. A green checkmark appears when valid; an actionable red badge describes errors (e.g. `"Line 2 checksum mismatch"`).
- **Keplerian Guardrails**: Eccentricity clamped to $[0.0, 0.999]$; semi-major axis must exceed Earth equatorial radius ($a > 6378.137\text{ km}$); inclination restricted to $[0^\circ, 180^\circ]$.

---

## 5. Sensor & Payload Panel (`SensorPanel`)

Located within the `Mission Geometry` dock tab:

```
┌────────────────────────────────────────────────────────────────────────┐
│ OPTICAL SENSOR & PAYLOAD GEOMETRY                                      │
├────────────────────────────────────────────────────────────────────────┤
│ Preset: [ High-Resolution Pushbroom (1.5° × 0.5°)               ▼ ]    │
│ Payload Name: [ Primary Optical Camera                               ] │
│ Geometry Type:   (●) Rectangular FOV         (○) Conical FOV           │
├────────────────────────────────────────────────────────────────────────┤
│ [ Rectangular FOV ]                                                    │
│ Across-Track FOV (FOV_x): [ 1.50 ] deg  (Cross-track optical swath)    │
│ Along-Track FOV (FOV_y):  [ 0.50 ] deg  (Along-track slit/integration) │
│                                                                        │
│ [ Conical FOV ] (When selected)                                        │
│ Full Cone Angle:          [ 10.00 ] deg (Half-cone γ = 5.00 deg)       │
│ Perimeter Discretization: [ 32    ] rays (Resolution for rendering)    │
├────────────────────────────────────────────────────────────────────────┤
│ SENSOR MOUNTING & BORESIGHT                                            │
│ Optical Boresight: +Z Axis (Fixed in Sensor Frame)                     │
│ Mounting Orientation (Euler YPR):                                      │
│   Yaw: [ 0.0 ] deg       Pitch: [ 0.0 ] deg       Roll: [ 0.0 ] deg   │
│ Mounting Offset (Body Frame):                                          │
│   X: [ 0.00 ] m          Y: [ 0.00 ] m            Z: [ 0.00 ] m       │
├────────────────────────────────────────────────────────────────────────┤
│ CALCULATED GROUND CHARACTERISTICS (Nadir at 561 km)                    │
│ Swath Width: 14.69 km       Along-Track Footprint: 4.90 km             │
│ Ground Footprint Area: 71.95 km²                                       │
└────────────────────────────────────────────────────────────────────────┘
```

> [!NOTE]
> Pushbroom imaging is represented as a high-aspect-ratio Rectangular FOV (e.g. $1.5^\circ \times 0.05^\circ$). To prevent user confusion, unverified TDI line-rate modeling is not exposed as a separate geometry type.

---

## 6. Forward Motion Compensation Panel (`FMCPanel`)

Located within the `Mission Geometry` dock tab:

```
┌────────────────────────────────────────────────────────────────────────┐
│ FORWARD MOTION COMPENSATION (FMC)                                      │
├────────────────────────────────────────────────────────────────────────┤
│ FMC Master Switch: [✔] Enable Forward Motion Compensation              │
│ Mode:   (○) Off          (●) Slowdown Factor         (○) Ground Lock   │
├────────────────────────────────────────────────────────────────────────┤
│ SLOWDOWN CONTROL                                                       │
│ Slowdown Factor (s): ──────────[  70 %  ]────────── [ 0.70 ]           │
│ Footprint Ground Speed: 30.0% of nominal (7.04 km/s ──► 2.11 km/s)     │
│ Optical Integration Multiplier: 3.33× dwell time                       │
├────────────────────────────────────────────────────────────────────────┤
│ EXECUTION WINDOW & CONSTRAINTS                                         │
│ Start Time: [ 15.0 ] s   End Time: [ 45.0 ] s   Duration: 30.0 s       │
│ Transition Ramp (t_ramp): [ 3.00 ] s (Quintic C² S-curve)              │
│ Max Allowable Pitch:      [ 30.0 ] deg                                 │
├────────────────────────────────────────────────────────────────────────┤
│ DIAGNOSTICS & ACTUATOR FEASIBILITY                                     │
│ Nominal Speed:  7042.9 m/s     Desired Speed:  2112.7 m/s              │
│ Achieved Speed: 2112.7 m/s     Residual Error: 0.000 m/s               │
│                                                                        │
│ Requested Slowdown:  70.0%                                             │
│ Achieved Slowdown:   70.0%                                             │
│ Maximum Feasible (s_max): [ 74.5% ]   [ ⚡ Auto-Calculate s_max ]      │
│                                                                        │
│ Feasibility:  Geometry [ PASS ]    ADCS [ PASS ]    Combined [ PASS ]  │
│ Limiting Constraint: RW-2 Torque (Peak: 0.029 Nm / Limit: 0.050 Nm)    │
│ Worst Actuator Margin: 41.2%                                           │
└────────────────────────────────────────────────────────────────────────┘
```

### 6.1 Critical UX Rule: Requested vs Maximum Feasible Slowdown
- **Requested Slowdown ($s$)**: The target value chosen by the mission analyst (e.g. $70\%$).
- **Maximum Feasible Slowdown ($s_{\max}$)**: The physical ceiling determined by the Phase 5 trade-study bisection search.
- **Never Overwrite Silently**: Clicking `[ ⚡ Auto-Calculate s_max ]` evaluates actuator limits and displays the recommendation in a distinct readout. It **never** silently alters the user's requested slider unless the user clicks an explicit `[ Apply s_max ]` action.

---

## 7. Timeline Representation of FMC

The application timeline represents FMC as a **distinct overlay pointing track**, visually decoupled from discrete Roll/Pitch/Yaw maneuver blocks:

```
Timeline (t = 0 s to 60 s)
┌────────────────────────────────────────────────────────────────────────┐
│ ROLL    │ Hold (0°) │              Sinusoidal Scan (±6°)    │ Hold (0°)│
├─────────┼───────────┼───────────────────────────────────────┼──────────┤
│ PITCH   │ Hold (0°) │                 Hold (0°)             │ Hold (0°)│
├─────────┼───────────┼───────────────────────────────────────┼──────────┤
│ FMC     │  (Idle)   │    ╱════════ Slowdown 70% ════════╲   │  (Idle)  │
│         │           │  Ramp                              Ramp│         │
└─────────┴───────────┴───────────────────────────────────────┴──────────┘
  0s                 15s 18s                         42s 45s           60s
```

- **Visual Style**: Tinted cyan bar with diagonal hatched start/end segments representing the $3\text{ s}$ quintic entry and exit ramps.
- **Non-Interference**: Demonstrates clearly that Roll scan continues undisturbed while along-track FMC pitch slows forward motion.

---

## 8. Unified Time Cursor & Playback Controls

A single master clock governs the entire user interface:
- Dragging the scrub bar instantly updates the **2D Ground Map satellite marker**, the **3D Mission View satellite/frustum**, the **Attitude Plots vertical cursor**, and the **ADCS Telemetry readouts**.

```
Bottom Control Strip:
┌────────────────────────────────────────────────────────────────────────────────────────────────┐
│ [⏮] [◀ 1s] [ ▶ Play ] [ 1s ▶] [⏹ Stop]  [ Loop: ✔ ]  Speed: [ 1x ▼ ]                           │
│ ────●───────────────────────────────────────────────────────────────  MET: 00:00:22.4 / 00:01:00 │
│ UTC: 2026-09-17 12:00:22.400 │ Lat: +38.45° │ Lon: -105.12° │ Alt: 561.4 km │ Status: PASS     │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Clocks**: Displays both **Mission Elapsed Time (MET)** (`00:00:22.4`) and **UTC Scenario Time** (`2026-09-17 12:00:22.400`).
- **Speed Multipliers**: $0.25\times, 0.5\times, 1\times, 2\times, 4\times$.

---

## 9. Status Color Language & State Machine Integration

The GUI adheres to a strict 4-color semantic palette:
- **Green (`#10b981` / `#064e3b`)**: `PASS` / `CURRENT` (Valid scientific result, all constraints satisfied).
- **Amber (`#f59e0b` / `#451a03`)**: `WARNING` / `STALE` (Edits made, calculation out of date, or marginal actuator usage $>80\%$).
- **Red (`#ef4444` / `#450a0a`)**: `FAIL` / `ERROR` (Constraint violated, actuator saturated, or invalid geometry).
- **Blue (`#3b82f6` / `#1e3a8a`)**: `CALCULATING` (Background worker active).

### State Machine Representation Across Views
| Solution State | Status Badge | 2D Map & 3D View | Telemetry Plots | STK Export Button |
|:---|:---|:---|:---|:---|
| **`NO_SOLUTION`** | `"No solution"` | Blank globe/map | Empty axes | Disabled |
| **`CALCULATING`** | `"Calculating…"` (Blue) | Previous result dimmed ($\alpha = 0.5$) | Previous plots dimmed | Disabled |
| **`CURRENT`** | `"✓ VALID"` (Green) | Fully visible, crisp colors | Active, interactive | **Enabled** |
| **`STALE`** | `"⚠ Stale"` (Amber) | Dimmed with `"Out of date"` banner | Dimmed with amber banner | Disabled |
| **`ERROR`** | `"✕ Error"` (Red) | Red notification banner | Red warning border | Disabled |

---

## 10. Parameter Help Catalog (Phase 7 Additions)

The runtime help system (`parameter_help.py`) is expanded with 20 concise, technically precise definitions:

```python
_PHASE7_DATA = (
    ("ORB01", "Orbit Source", "Selects SGP4 propagation from TLE or analytical two-body Keplerian propagation."),
    ("ORB02", "TLE Line 1", "Standard 69-character NORAD TLE Line 1 containing catalog ID, inclination, and drag terms."),
    ("ORB03", "TLE Line 2", "Standard 69-character NORAD TLE Line 2 containing orbit shape, RAAN, perigee, and mean motion."),
    ("ORB04", "Semi-major Axis", "Distance from Earth center to orbit ellipse semi-major axis (a > 6378.137 km) [km]."),
    ("ORB05", "Orbit Eccentricity", "Orbital shape parameter (0.0 = circular, 0 < e < 1 = elliptical)."),
    ("ORB06", "Orbit Inclination", "Angle between orbital plane and Earth equatorial plane [0–180 deg]."),
    ("ORB07", "RAAN", "Right Ascension of Ascending Node measured from vernal equinox on the equator [deg]."),
    ("ORB08", "Argument of Perigee", "Angle from ascending node to orbit periapsis along orbital plane [deg]."),
    ("SEN01", "Sensor Geometry", "Selects Rectangular (pushbroom/framing) or Conical (circular/radiometer) optical FOV."),
    ("SEN02", "Across-Track FOV", "Full optical field of view across the flight direction (FOV_x) [deg]."),
    ("SEN03", "Along-Track FOV", "Full optical field of view along the flight direction (FOV_y) [deg]."),
    ("SEN04", "Cone Half-Angle", "Angular radius of conical optical field of view (gamma) [deg]."),
    ("SEN05", "Mounting Rotation", "Euler YPR rotation transforming Sensor frame into Satellite Body frame [deg]."),
    ("SEN06", "Mounting Offset", "Physical translation of optical nodal point in satellite body coordinates [m]."),
    ("FMC01", "FMC Mode", "Forward Motion Compensation mode: Off, Slowdown Factor, or Ground Lock."),
    ("FMC02", "Slowdown Factor", "Fractional reduction in apparent along-track footprint ground speed (0.0–1.0)."),
    ("FMC03", "Ground Lock", "Specialized FMC mode holding boresight locked to initial ground intercept point."),
    ("FMC04", "FMC Window", "Simulation time interval [t_start, t_end] during which FMC pointing is active [s]."),
    ("FMC05", "Transition Ramp", "Duration of quintic C² S-curve ramp eliminating angular acceleration spikes [s]."),
    ("FMC06", "Max Off-Nadir Pitch", "Safety threshold limiting maximum allowable FMC pitch tilt from Nadir [deg]."),
    ("FMC07", "Achieved Ground Speed", "Realized instantaneous footprint ground velocity across WGS84 surface [km/s]."),
    ("FMC08", "Maximum Feasible Slowdown", "Upper physical limit of slowdown factor determined by reaction wheel margins."),
)
```

---

## 11. Responsive Layout Wireframes

### 11.1 Laptop Resolution: 1366 × 768
On small displays, the central workspace uses **tabbed switching** between Plots, 2D Map, and 3D View:

```
┌────────────────────────────────────────────────────────────────────────────┐
│ Menu Bar: File | Edit | Mission | Export | Help              [Basic/Adv ▼] │
├──────────────────────────┬─────────────────────────────────────────────────┤
│ CONFIG DOCK (Tabs)       │ ANALYSIS WORKSPACE (Tabbed)                     │
│ [Maneuvers][Geom][ADCS]  │ [ 2D Ground Map ] [ 3D Mission ] [ Plots ] [Mtr]│
│ ┌──────────────────────┐ │ ┌─────────────────────────────────────────────┐ │
│ │ ORBIT CONFIGURATION  │ │ │                                             │ │
│ │ Source: (●) TLE (○)Kp│ │ │         2D EQUIRECTANGULAR GROUND MAP       │ │
│ │ Alt: 561 km  Inc:97.6│ │ │         (Full width, responsive canvas)     │ │
│ ├──────────────────────┤ │ │                                             │ │
│ │ SENSOR PAYLOAD       │ │ └─────────────────────────────────────────────┘ │
│ │ Rect: 1.5° × 0.5°    │ ├─────────────────────────────────────────────────┤
│ ├──────────────────────┤ │ TIMELINE STRIP                                  │
│ │ FMC SLOWDOWN (70%)   │ │ ROLL: [==== Scan ±6° ====]  FMC: [== 70% ==]    │
│ │ s = 0.70  [PASS]     │ ├─────────────────────────────────────────────────┤
│ └──────────────────────┘ │ PLAYBACK: [▶] [Scrub: ──────●───] MET: 00:22.4  │
└──────────────────────────┴─────────────────────────────────────────────────┘
```

### 11.2 Desktop Resolution: 1920 × 1080
On full HD displays, the central workspace supports **Side-by-Side Dual Viewports** (e.g. 2D Map on the left, 3D Mission Globe on the right, with Plots below):

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│ Menu Bar: File | Edit | Mission | Export | Help           Mode: [ Basic | Advanced ▼ ]   │
├──────────────────────┬────────────────────────────────────┬─────────────────────────────┤
│ CONFIGURATION DOCK   │ 2D GROUND VIEW                     │ 3D MISSION VIEW             │
│ ┌──────────────────┐ │ ┌────────────────────────────────┐ │ ┌─────────────────────────┐ │
│ │ ORBIT & SENSOR   │ │ │                                │ │ │       WGS84 GLOBE       │ │
│ │ SSO 561 km       │ │ │       2D GROUND TRACK          │ │ │       & 3D FRUSTUM      │ │
│ │ Rect 1.5° × 0.5° │ │ │       & SWATH CORRIDOR         │ │ │                         │ │
│ ├──────────────────┤ │ └────────────────────────────────┘ │ └─────────────────────────┘ │
│ │ FMC CONTROLS     │ ├────────────────────────────────────┴─────────────────────────────┤
│ │ Slowdown 70%     │ │ KINEMATICS & GROUND VELOCITY PLOTS                               │
│ │ [PASS - 41% Mgn] │ │ [ Attitude Angles ] [ Ground Speed: 7.0 -> 2.1 km/s ] [ RW Trq ] │
│ └──────────────────┘ ├──────────────────────────────────────────────────────────────────┤
│                      │ TIMELINE STRIP: ROLL [== Scan ==] | FMC [==== 70% Slowdown ====] │
│                      │ PLAYBACK: [▶] [Scrub: ─────────●────────] MET: 00:22.4 | UTC...  │
└──────────────────────┴──────────────────────────────────────────────────────────────────┘
```
