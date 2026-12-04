# Satellite AOCS & Attitude Designer — Open-Source Mission Analysis Simulator (v4-dev)

> **100% Open Source (MIT License)** — Built for Senior Mission Analysts, AOCS Engineers, CubeSat/SmallSat teams, and Aerospace Researchers. Contributions, extensions, and community-driven mission plugins are welcome.

A native desktop engineering application for designing, simulating, visualizing, and analyzing spacecraft attitude trajectories, orbital mission geometry, and closed-loop 6-DOF ADCS/AOCS performance.

> **Origin & Evolution:** This project originally started as a utility to design attitude profiles and export precomputed `.a` files for Ansys STK. While full STK 13 `.a` export remains supported for interoperability, the project has outgrown that initial scope and evolved into a standalone, open-source satellite AOCS and mission-analysis simulator. STK is **not** required.

Build complex single-axis and multi-axis attitude profiles (Holds, Slews, Repeating Scans, Forward Motion Compensation, Target/Sun Pointing), propagate orbits (Keplerian, SGP4, J2 Secular & Numerical RK45), evaluate orbit-coupled space environment & physics disturbances, run closed-loop 6-DOF simulations (Sensors, MEKF, Reaction Wheels, Magnetorquers, RCS, ECSS Mode State Machine), inspect synchronized 2D WGS84 ground tracks and 3D spacecraft orientation, and export CSV/JSON engineering reports alongside STK 13 `.a` trajectories.

---

## Option A — Windows Executable

Download `STK-Attitude-Designer-v3.0.0-win64.zip`, verify its SHA-256 value against
`SHA256SUMS.txt`, extract the complete folder, and run `STK Attitude Designer.exe`.
The onedir distribution includes Python, Qt, VTK, NumPy, SciPy, Matplotlib and all runtime
assets; Python and STK do not need to be installed. Keep the executable beside its
`_internal` directory.

## Option B — Python 3.9.4

Python 3.9.4 is the supported lowest version. From an extracted source release or clone:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U "pip<26"
python -m pip install -r requirements-py39.txt
python -m pip install -e . --no-deps
python -m stk_attitude_designer
```

For CMD, activate with `.venv\Scripts\activate.bat`. The helper
`powershell -ExecutionPolicy Bypass -File scripts\run_py39.ps1 -Install` validates that the
interpreter is exactly Python 3.9.4, creates the environment, installs it, and launches the app.

## Restricted / Offline Windows Computer

On an internet-connected Windows x64 PC with Python 3.9, create a binary-only wheelhouse:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_py39_wheelhouse.ps1
```

Copy the source tree and `wheelhouse` directory to the restricted PC, then run:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --no-index --find-links wheelhouse -r requirements-py39.txt
python -m pip install --no-index --no-build-isolation -e . --no-deps
python -m stk_attitude_designer
```

This workflow uses Windows x64 CPython 3.9 wheels and does not require a compiler or
administrator rights.

---

## Key Features

- **Two purpose-built analysis workspaces**:
  - **Basic Analysis / Análisis Básico** keeps the attitude program, full-width timeline, Angle/Rate plots, high-value metrics, validation state and safe export in the primary workflow.
  - **Advanced Analysis / Análisis Avanzado** exposes mission/STK settings, limits, complete profile controls, geometry/inertia, reaction wheels, disturbances, payload, power, Monte Carlo and optimization.
  - Both workspaces edit one project model. Switching workspaces does not recalculate, reset or duplicate physical parameters.
- **Sequential Attitude Program**: Chain Hold, Slew, Periodic Scan and imported CSV segments; select blocks directly on Roll/Pitch/Yaw tracks; zoom/fit and scrub in sync with plots and 3D. Same-axis conflicts are blocked, while different-axis segments may run concurrently.
- **Result-validity safety**: `NO_SOLUTION`, `CALCULATING`, `CURRENT`, `STALE` and `ERROR` are explicit UI states. Every solution-dependent export is disabled unless the result is current and has no blocking errors.
- **Contextual engineering help**: Editable parameters use stable field IDs and centrally maintained tooltip text derived from `docs/ux_ui_parameter_help_catalog.md`.

- **Aerospace Dark Theme & Responsive 3-Pane Layout**:
  - **Left Pane**: Maneuver sequence manager, contextual kinematic parameter editor, and real-time engineering metrics panel.
  - **Center Pane**: Prominent multi-channel kinematic plots (Attitude Angles, Body Rates, Body Accelerations) with channel checkboxes, transition discontinuity markers, and synchronized scrub cursor.
  - **Right Pane**: Embedded PyVista 3D spacecraft viewer with camera presets (Isometric, Nadir, Velocity, Normal), telemetry HUD, coordinate triad toggles, and CAD model importer.
  - **Full-width Timeline**: Roll/Pitch/Yaw occupancy, segment state and playback cursor remain readable independently of pane widths.
  - **Bottom Bar**: Precision playback controller with scrub slider, jump controls, variable speed playback (`0.25x` to `4x`), loop toggle, and real-time validation status badge.
- **Advanced Maneuver Modeling**:
  - **Hold Maneuvers**: Fixed orientation dwelling on chosen axes.
  - **Slew Maneuvers**: Linear, Half-Cosine, Bang-Bang, Bang-Coast-Bang (auto rate-limited), Quintic polynomial, and 7-phase Jerk-limited S-Curves.
  - **Repeating Scans**: Support for **Entire Simulation** (repeating indefinitely over orbits up to thousands of seconds), **Fixed Cycle Count**, or **Fixed Duration**. Configurable initial positions (Minimum, Center, Maximum, Custom start angle) and initial direction with correct partial turnaround legs.
- **STK 13 Export & Pre-Export Verification**:
  - Local structural and numerical checks for STK 13 ASCII `.a` attitude files.
  - Extrinsic 321 Yaw-Pitch-Roll sequence ($R = R_x(\phi) R_y(\theta) R_z(\psi)$).
  - Scalar-last quaternion normalization ($q_1, q_2, q_3, q_4$ where $q_4$ is scalar) with reference-to-body coordinate mapping.
  - Monotonically increasing time grid with exact boundary knot injection.
  - Pre-export verification dialog summarizing duration, sample count, file size, limit checks, and STK compliance checklist.

---

## Screenshots

| Redesigned Main Window | Pre-Export Verification & STK Compliance |
|:---:|:---:|
| ![Main Window](docs/screenshots/main_window.png) | ![Pre-Export Dialog](docs/screenshots/pre_export_dialog.png) |

---

## Quick Start Guide: Designing a ±30° Roll Pendulum Scan

The normal path stays in **Basic Analysis**: load **Realistic Pendulum**, select the Scan block, edit Axis/Min/Max/Profile and Period or Rate, inspect Angle/Rate and the validation badge, scrub or play the 3D preview, then export once the result is `CURRENT`. Use **Advanced Analysis** only when mission/STK settings or the full ADCS model need adjustment.

Follow these 10 steps to design a standard Earth observation across-track pendulum scan and export it to STK 13:

1. **Launch the Application**:
   ```powershell
   .\.venv\Scripts\python.exe -m stk_attitude_designer
   ```
2. **Configure Mission Timeline when needed**:
   - Select **Advanced Analysis**, then the **Mission Config** tab. A preset already supplies usable defaults, so this step is optional for the Basic workflow.
   - Set **Duration [s]** to `300.0` (or `5700.0` for a full 95-minute LEO orbit).
   - Set **Calculation Step dt [s]** to `0.1` (10 Hz resolution).
   - Verify **Reference Frame** is set to `VVLH` (Vehicle Velocity Local Horizontal).
3. **Add or Select a Scan Segment**:
   - Return to **Basic Analysis** and the **Attitude** tab.
   - Click **Add Segment** / **Insert Template**, or choose **Load Preset ▾ → Realistic Pendulum (Roll ±30° S-Curve, Entire Sim)**.
4. **Set Scan Axis and Boundaries**:
   - In the **Maneuver Editor**, set **Scan Axis** to `Roll`.
   - Set **Min Angle [deg]** to `-30.0` and **Max Angle [deg]** to `+30.0` (Total excursion: `60.0°`).
5. **Configure Repeat Mode**:
   - In the **Repeat & Boundary Mode** section, select **Repeat Mode**: `Entire Simulation`.
   - Notice that the scan automatically repeats across the full 300 s timeline, visible in the top timeline track.
6. **Set Initial State & Direction (Advanced, optional)**:
   - Initial-state controls are intentionally hidden in Basic and preserved in the shared project model.
   - Set **Start Position** to `Center (0°)`.
   - Set **Initial Direction** to `+ Increasing (towards Max)`.
   - The engine automatically creates a 30s partial initial leg from $0^\circ \to +30^\circ$, followed by continuous full $60^\circ$ swings.
7. **Select Profile Kinematics**:
   - **For Ideal Scan**: Select **Profile**: `Triangle (Ideal rate)`. Set **Define By**: `Angular Rate` with **Rate**: `1.0 deg/s`. (Half-cycle = 60s, Period = 120s). Notice the amber warning badge reporting rate-step discontinuities at turnaround points.
   - **For Realistic Spacecraft Scan**: Select **Profile**: `S-Curve (Jerk-limited)`. Set **Max Rate**: `1.0 deg/s`, **Max Accel**: `0.15 deg/s²`, **Max Jerk**: `0.05 deg/s³`. Notice the green badge `✓ ALL CONSTRAINTS VALID` indicating smooth, physically realizable actuation.
8. **Inspect Kinematics & 3D Orientation**:
   - In the center plot panel, verify the attitude angle, body rate $p$, and body acceleration $\dot{p}$ profiles.
   - Use the bottom playback bar to press **▶ Play** or drag the scrub slider.
   - In the right 3D viewer, click camera presets (**Nadir**, **Velocity**, **ISO**) to inspect sensor boresight motion relative to the VVLH ground plane.
9. **Check Engineering Metrics**:
   - Review the **Metrics Panel** at the bottom of the left pane to verify:
     - Half-cycle duration ($60.0$ s) and full cycle period ($120.0$ s).
     - Peak body rates vs spacecraft ADCS limits.
10. **Export to STK 13**:
    - Click **Export STK .a…** on the toolbar or playback bar.
    - Review the **Pre-Export Verification Dialog** checklist confirming STK 13 compliance, quaternion unit normalization ($|\ \|q\| - 1\ | < 10^{-12}$), and limit margins.
    - Click **Proceed with STK Export…**, choose your file path, and load the resulting `.a` file into your STK 13 satellite under **Basic → Attitude → Precomputed**.

---

## Ideal (Triangle) vs. Realistic (S-Curve) Dynamics

Spacecraft attitude profile design requires balancing mission geometry requirements with real physical actuator constraints:

```
           IDEAL TRIANGULAR SCAN                         REALISTIC S-CURVE SCAN
Angle:                                       Angle:
  +30°   /\      /\                            +30°   /‾\      /‾\
    0°  /  \    /  \                             0°  /   \    /   \
  -30° /    \  /    \                         -30° _/     \_/     \_
Rate:                                        Rate:
  +1°/s ‾‾‾|    |‾‾‾                           +1°/s   /‾‾\     /‾‾\
    0  ----+----+----                            0  --+----+---+----+--
  -1°/s    |____|                             -1°/s     \__/     \__/
Accel:                                       Accel:
  ±∞    |!|  |!|  (Infinite spikes)            +α    /\       /\
    0  -+----+----+--                            0  ----+----+---+----+--
                                               -α        \/       \/
```

### 1. Ideal Triangular Scan
- **Kinematics**: Constant angular velocity ($\dot{\theta} = \pm 1.0^\circ/\text{s}$), instantaneous velocity reversal at peaks ($\Delta \dot{\theta} = 2.0^\circ/\text{s}$ in $\Delta t \to 0$).
- **Physics**: Implies **infinite angular acceleration** ($\alpha \to \infty$) and **infinite torque** ($\tau = I \alpha \to \infty$), with **infinite jerk** ($j \to \infty$).
- **Use Case**: Mission concept studies, optical coverage footprint approximations, and ideal geometric ground track modeling.
- **Engine Handling**: Automatically flagged with `IdealDiscontinuity` events and validation warnings. Plot engine displays the exact mathematical velocity jump without fictitious finite spikes.

### 2. Realistic Jerk-Limited S-Curve Scan
- **Kinematics**: 7-phase motion profile with continuous position, continuous velocity, continuous acceleration, and bounded jerk ($j \le j_{max}$).
- **Physics**: Reaction wheels and torque rods exert finite, smooth torques without exciting spacecraft flexible solar array modes, antenna vibrations, or optical bench jitter.
- **Turnaround Dynamics**: S-curve turnarounds smoothly decelerate to zero velocity, reverse direction, and accelerate back to scanning speed, extending the nominal half-cycle slightly (e.g., from 60.0s to ~65.0s depending on $a_{max}$ and $j_{max}$).
- **Engine Handling**: Passes all ADCS constraints with zero discontinuities.

---

## Scientific Rigor & Kinematics Formulation

### STK 321 Euler Sequence vs. SO(3) Body Rates

A common error in attitude tools is assuming that Euler angle rates $(\dot{\phi}, \dot{\theta}, \dot{\psi})$ equal spacecraft body rates $(p, q, r)$.

For the STK 321 extrinsic Yaw-Pitch-Roll sequence ($R = R_x(\phi) R_y(\theta) R_z(\psi)$), the exact analytical kinematic transport equations are:

$$\begin{aligned}
p &= \dot{\phi} \cos\theta \cos\psi + \dot{\theta} \sin\psi \\
q &= -\dot{\phi} \cos\theta \sin\psi + \dot{\theta} \cos\psi \\
r &= \dot{\phi} \sin\theta + \dot{\psi}
\end{aligned}$$

When single-axis maneuvers execute in isolation ($\theta = \psi = 0$), $p = \dot{\phi}$. However, during combined maneuvers (e.g. Roll across-track scan + Pitch forward motion compensation), significant kinematic cross-coupling occurs.

**STK Attitude Designer computes exact body rates directly from the SO(3) Lie algebra matrix logarithm**:

$$\omega^\times = \frac{\log(R_k^{-1} R_{k+1})}{\Delta t}$$

This invariant formulation guarantees machine-precision accuracy ($< 10^{-7}\ ^\circ/\text{s}$) regardless of rotation magnitude, avoiding Euler singularity gimbal lock artifacts.

---

## Mission Presets Included

The application includes 11 editable engineering presets accessible from **File → Mission Presets** or the toolbar:

1. **30° Slew (Roll 0 → +30°)**: 30° roll reorientation using 7-phase S-curve kinematics ($v_{max} = 2^\circ/\text{s}, a_{max} = 0.3^\circ/\text{s}^2, j_{max} = 0.1^\circ/\text{s}^3$).
2. **Ideal Pendulum (Roll ±30°, 1°/s, Entire Sim)**: Classic triangular roll scan repeating continuously across the simulation with 60s half-cycles and 120s period.
3. **Realistic Pendulum (Roll ±30° S-Curve, Entire Sim)**: Physically smooth roll scan with S-curve turnaround dynamics respecting ADCS rate, acceleration, and jerk limits.
4. **EO Across-Track Scan (Roll ±6° S-Curve)**: High-agility narrow-swath Earth observation across-track pushbroom imaging scan.
5. **EO Roll + Pitch Combined**: Concurrent Roll across-track swath scan with continuous Pitch forward-motion compensation (FMC) sinusoidal pitch nod.
6. **Nadir Hold**: Zero-relative-attitude hold for nominal operations.
7. **Slew-Hold-Return**: Editable acquisition, dwell, and return sequence.
8. **Target Dwell Approximation**: Target acquisition followed by an explicit hold.
9. **Safe Mode Hold**: Simple neutral safe-attitude placeholder.
10. **Sun Pointing Placeholder**: Clearly labelled geometry placeholder for later mission-specific editing.
11. **Momentum Dump Sequence**: Hold with Preliminary ADCS, disturbance buildup, and automatic unloading enabled.

---

## Verification & Test Suite

Run the full automated test suite covering kinematics, timeline engines, backward compatibility, and GUI components:

```powershell
.\.venv\Scripts\python.exe -m pytest --basetemp=".\.pytest_tmp" -o "cache_dir=.\.pytest_tmp\.cache"
```

The automated suite covers the following areas (the optional STK API integration test is
skipped when STK is absent):
- `test_kinematics.py`: Analytical SO(3) body rates validation, YPR 321 kinematics, and finite difference convergence.
- `test_timeline.py`: Cases 1–6 (Linear slew rates, Ideal pendulum timing, Sinusoid peak rate/accel, BCB phases, Orbit simulation repeats, Center-start partial legs, Dwell intervals, and S-curve continuity).
- `test_io_export.py`: STK 13 `.a` syntax, quaternion normalization, CSV export, and project migration through schema v4.
- `test_ux_ui_implementation.py`: Basic/Advanced state sharing, sequential program semantics, stale-result/export safety, geometry persistence, parameter help and timeline GUI smoke coverage.
- `test_adcs.py`: Inertia, Euler torque, allocation/sign convention, nonuniform wheel integration, saturation, disturbances, settling, payload, power, optimization, Monte Carlo, and 50,001-sample operation.
- `test_adcs_io.py`: Wheel-library import plus ADCS CSV, JSON, and engineering-report export.
- `test_gui.py`: Offscreen GUI orchestration, Preliminary ADCS, failed-wheel reallocation, preset loading, metrics, and pre-export checks.

---

## Preliminary ADCS mode (v3)

The center workspace now has a major **ADCS / PAYLOAD / POWER** tab. Select
**Preliminary ADCS** in its fidelity selector to run the lightweight dynamics layer;
**Kinematics Only** remains the default for backward compatibility. A generic EO
spacecraft inertia and four-wheel pyramid are supplied for demonstration only. All
wheel values remain editable and are not vendor-qualified.

The computation has one source of attitude truth:

```text
Project → Spacecraft Geometry / Inertia → AttitudeSolution → rigid-body dynamics
        → wheel allocation & controllability checks → wheel state integration
        → payload/settling → power proxy → AdcsSolution
```

### Spacecraft Mass & Geometry Inertia Model

The application supports dual inertia definition modes:
* **Mode A (Manual Diagonal Tensor)**: Direct entry of principal moments of inertia ($I_{xx}, I_{yy}, I_{zz}$) and off-diagonal cross-products.
* **Mode B (Parametric Geometry Estimation)**: Analytical estimation for a representative 100 kg-class Earth observation satellite consisting of a cuboid bus ($M_{\text{bus}}$, $L_x \times L_y \times L_z$) and two symmetric deployable solar array wings on $\pm Y$ ($M_{\text{wing}}$, $L_{\text{panel}} \times W_{\text{panel}}$). Moments of inertia are calculated analytically via the parallel-axis theorem:
  $$I_{xx} = \frac{1}{12} M_{\text{bus}} (L_y^2 + L_z^2) + 2 \left[ \frac{1}{12} M_{\text{wing}} W_{\text{panel}}^2 + M_{\text{wing}} \left(\frac{L_y}{2} + \frac{L_{\text{panel}}}{2}\right)^2 \right]$$
  $$I_{yy} = \frac{1}{12} M_{\text{bus}} (L_x^2 + L_z^2) + 2 \left[ \frac{1}{12} M_{\text{wing}} (L_{\text{panel}}^2 + W_{\text{panel}}^2) \right]$$
  $$I_{zz} = \frac{1}{12} M_{\text{bus}} (L_x^2 + L_y^2) + 2 \left[ \frac{1}{12} M_{\text{wing}} L_{\text{panel}}^2 + M_{\text{wing}} \left(\frac{L_y}{2} + \frac{L_{\text{panel}}}{2}\right)^2 \right]$$
  A single click on **Copy Estimated to Manual** copies the computed values into the manual tensor for custom fine-tuning.

### Procedural 3D Spacecraft & Slender Engineering Arrows

* **Procedural NewSpace Model**: Tied directly to the spacecraft geometry parameters as a single source of truth. Includes gold MLI bus casing, deployable solar wings on $\pm Y$, an optical payload telescope aperture and baffle on $+Z$, twin canted star tracker optical heads, a zenith GNSS patch antenna on $-Z$, and communication patches.
* **Slender Engineering Vectors**: Replaced bulky default 3D cones with slender aerospace vector shafts and sharp tips. Provides distinct visual channels for Body axes (+X red, +Y green, +Z blue), VVLH reference frame, golden Boresight vector, cyan Nadir vector, and purple Reaction Wheel spin axes. Vector scale is adjustable from `0.4x` to `3.0x` with individual visibility toggles.

### Equations, Sign Conventions & Graceful Controllability

Internal dynamics use SI units. Body torque is evaluated from physical body rates:

$$\tau_{required}=I\dot{\omega}+\omega\times(I\omega)+\tau_{disturbance}.$$

Wheel axes are the columns of $A$. Positive wheel torque increases wheel momentum along its positive axis and applies equal-and-opposite spacecraft torque:

$$\tau_{spacecraft}=-A\tau_w,\qquad \tau_w=-A^+\tau_{required}.$$

* A well-conditioned orthogonal 3×3 configuration uses an exact inverse; redundant configurations use a Moore–Penrose or weighted minimum-norm pseudoinverse.
* **Graceful Controllability Loss**: If disabled wheels reduce allocation rank below 3 ($\text{rank} < 3$), the system does not raise uncaught runtime exceptions. Instead, zero wheel torque is safely allocated, a high-severity `ControllabilityLoss` event is emitted, actuator margins drop to $-100\%$, and a prominent amber/red Controllability Warning banner is displayed in the Actuators tab.

### Reaction Wheel Sizing Helper

The Actuators panel includes a built-in **Reaction Wheel Sizing Helper**:
* Automatically evaluates the peak body torque, peak wheel torque, peak angular momentum, and peak wheel speed required across the entire designed attitude timeline.
* Displays recommended sizing metrics with selectable engineering margin presets (**+20%**, **+30%**, or **Custom Margin**).
* Features an **Apply Sizing to Wheels** action that instantly resizes the wheel capability parameters ($T_{\text{max}}$, $H_{\text{max}}$, $\Omega_{\text{max}}$) across all wheels with chosen safety margins.

### Polished 6-Step Workflow & Compact Project Summary

* **Numbered Workflow Tabs**: Organized logically from mission setup to validation:
  1. `1. Attitude` (Timeline & Maneuver Sequencing)
  2. `2. Spacecraft` (Mass, Bus Dimensions, Inertia Model)
  3. `3. Actuators` (Reaction Wheel Layout, Allocation & Sizing)
  4. `4. Payload & Power` (Settling, Pointing Jitter, Power Proxy)
  5. `5. Analysis` (Dynamic Results, Power & Usability)
  6. `6. Mission Config & Limits` (Simulation dt, Duration, STK Limits)
* **Mode Toggle**: Switch seamlessly between **Basic Mode** (streamlined for quick kinematic timeline design) and **Advanced Mode** (unveiling full ADCS dynamics, power proxies, Monte Carlo, and optimization).
* **Telemetry Bar**: Persistent compact summary bar above plots displaying duration, spacecraft mass, inertia mode, active maneuvers, reaction wheel count, allocation rank, and live feasibility badge.

### Payload, Pointing, and Power

Settling can be a fixed interval after maneuver ends/scan reversals or a sustained rate-and-acceleration threshold. Payload usability combines settling, off-nadir, body-rate, acceleration, and jitter limits. Exposure-start windows require every sample over the configured exposure to remain valid. The pointing panel reports preliminary RSS knowledge, control, stability, and absolute-error proxy metrics.

The **Preliminary Power Proxy** adds base spacecraft power, editable wheel idle/speed/torque terms, and payload off/standby/imaging states. It reports instantaneous and peak power plus trapezoidally integrated Wh.

### Optimization and Monte Carlo

* **Bounded-Search Optimization**: Optimization for minimum slew time, maximum scan rate, and maximum complete scan cycles. Bounded search accounts for maneuver start times, ensuring scan cycles correctly fit within available remaining durations.
* **Monte Carlo Robustness**: Runs 10, 50, 100, 500, or 1000 seeded trials asynchronously with parametric uncertainties on inertia, initial speed, wheel torque, disturbance torques, and pointing jitter. Histograms and P5/P50/P95 percentiles are reported.

### Engineering Exports

* Full Ansys STK 13 ASCII `.a` attitude file export with pre-export compliance verification.
* Comprehensive ADCS CSV trajectory export, JSON summary metrics, and Markdown engineering reports.

---

## Technical Mini-Wiki & Local Documentation Server

The project includes a comprehensive 26-chapter technical and user wiki located in `docs/wiki/`, formatted with YAML front matter for RAG/notebook ingestion and rendered as an interactive, searchable local website via MkDocs Material.

### Serving the Wiki Locally (localhost:8000)

To start the interactive documentation server with live search, dark/light theme toggle, and math rendering:

```powershell
# Via Python runner:
python scripts/serve_wiki.py

# Or via PowerShell script:
.\scripts\serve_wiki.ps1
```

Open your browser to: **`http://127.0.0.1:8000/`**

### Building Static Documentation

To compile the entire documentation suite to static HTML files in the `site/` directory:

```powershell
python -m mkdocs build --strict
```

### Wiki Table of Contents

* **Getting Started**: [01. Installation & Quickstart](docs/wiki/01_getting_started.md) · [02. Basic Analysis Workspace](docs/wiki/02_basic_analysis.md) · [03. Advanced Analysis Workspace](docs/wiki/03_advanced_analysis.md)
* **Maneuvers & Kinematics**: [04. Attitude Programming & Timeline](docs/wiki/04_attitude_programming.md) · [05. Maneuvers Guide](docs/wiki/05_maneuvers.md) · [06. Profile Kinematics & S-Curves](docs/wiki/06_profiles.md)
* **Spacecraft Modeling & ADCS**: [07. Spacecraft 3D Model](docs/wiki/07_spacecraft_model.md) · [08. Mass & Inertia Estimation](docs/wiki/08_mass_geometry_inertia.md) · [09. Reaction Wheels & Allocation](docs/wiki/09_reaction_wheels.md) · [10. Preliminary ADCS Dynamics](docs/wiki/10_adcs_analysis.md)
* **Mission Sizing & Studies**: [11. Payload & Usability](docs/wiki/11_payload_analysis.md) · [12. Solar Power & Battery SoC](docs/wiki/12_power_proxy.md) · [13. Maneuver Optimization](docs/wiki/13_optimization.md) · [14. Monte Carlo Uncertainty](docs/wiki/14_monte_carlo.md)
* **UI & Validation**: [15. 3D Attitude Viewer](docs/wiki/15_3d_viewer.md) · [16. Plots & Results](docs/wiki/16_plots_and_results.md) · [17. Validation & State Machine](docs/wiki/17_validation_and_state_machine.md)
* **Interoperability & Reference**: [18. STK 13 Attitude (.a) Export](docs/wiki/18_stk_export.md) · [19. Project Files & Serialization](docs/wiki/19_project_files.md) · [20. Troubleshooting & Pitfalls](docs/wiki/20_troubleshooting.md) · [21. Scientific & Math Conventions](docs/wiki/21_scientific_conventions.md) · [22. System Architecture](docs/wiki/22_architecture.md) · [23. Developer & Extension Guide](docs/wiki/23_developer_guide.md) · [24. Testing & Verification Suite](docs/wiki/24_testing.md) · [25. Glossary of Terms & Symbols](docs/wiki/25_glossary.md) · [26. Frequently Asked Questions (FAQ)](docs/wiki/26_faq.md)

---

## v4 Capabilities (Implemented on `main`)

- **Corporate CAE Desktop Interface**: Restrained charcoal & steel-blue engineering theme, 1 px structural dividers, tabular monospace telemetry, synchronized 2D WGS84 ground-track/footprint map, and 3D PyVista viewer.
- **Tier P0 — Orbit-Coupled Space Environment & Physical Sizing (`environment/`, `orbit/`, `adcs/`)**:
  - **Space Environment**: Analytical Sun ephemeris, conical umbra/penumbra eclipse fraction, orbital solar $\beta$-angle, WMM2025 geomagnetic field model (`B_eci`, `B_ecef`), and piecewise exponential atmosphere with $F_{10.7}$ correction.
  - **J2 Orbit Propagation (`J2Propagator`)**: Secular J2 drift (RAAN, argument of perigee, mean anomaly) plus optional RK45 numerical propagation with aerodynamic drag.
  - **Physical Disturbance Torques**: Gravity Gradient ($\frac{3\mu}{r^3}\hat{n}\times I\hat{n}$), Aerodynamic drag, Solar Radiation Pressure (SRP), and Residual Magnetic Dipole ($\mathbf{m}_{\text{res}} \times \mathbf{B}$).
  - **Reaction Wheel Physics**: Gyroscopic wheel-body coupling ($\boldsymbol{\omega} \times A\mathbf{h}_w$), zero-crossing stiction band detection (`minimum_speed_rpm`), LP pure-axis torque authority, and sub-step desaturation integration.
  - **Solar Generation & Battery SoC**: Solar array cosine efficiency, net bus power, battery State-of-Charge (SoC) / Depth-of-Discharge (DoD), and `BATTERY_SOC_LOW` (< 20%) alerts.
  - **Keep-Out & Pointing Laws**: Vectorized Sun/Earth-limb/Moon exclusion cone checks (`evaluate_keepout_cones`), `GeodeticTargetPointingLaw` (lat/lon/alt target tracking), and `SunPointingLaw`.
- **Tier P1 — Closed-Loop 6-DOF AOCS Simulator (`adcs/closed_loop/`)**:
  - **Truth vs. Estimate vs. Reference Separation**: Fixed-step RK4 coupled body-wheel dynamics separating `ReferenceState`, `TruthState`, and `EstimatedState` (`AnalysisFidelity.CLOSED_LOOP_AOCS`).
  - **Seeded Sensor Suite**: Star Tracker (anisotropic NEA, FIFO latency, Sun/Earth/rate blinding), Gyro/IMU (ARW, RRW, Gauss-Markov bias instability), Sun Sensor (FOV, eclipse dropout), and 3-axis Magnetometer.
  - **Attitude Determination**: `TRIAD` / `QUEST` coarse initialization + 6-state **MEKF** (3-axis attitude error + gyro bias) with Joseph-form covariance updates and sensor-outage coasting.
  - **Actuators & Control Laws**: Reaction Wheels (saturation + viscous/Coulomb friction), Magnetorquers ($\boldsymbol{\tau} = \mathbf{m}\times\mathbf{B}$), RCS Thrusters (MIB deadband, $I_{\text{sp}}$, propellant depletion), *B-dot* detumbling, *Eigenaxis* slew, PID/LQR fine-pointing, and MTQ momentum unloading.
  - **ECSS-E-ST-60-30C Mode State Machine & FDIR**: Explicit transitions across `DETUMBLE` $\rightarrow$ `SAFE_SUN_ACQ` $\rightarrow$ `COARSE_NADIR` / `FINE_NADIR` / `TARGET_TRACK` / `MOMENTUM_UNLOAD` / `SAFE_FAULT` with dwell timers and fault-recovery guards.

---

## What Senior Mission Analysts & AOCS Engineers Need — Open-Source Roadmap

This project is committed to remaining **100% Open Source under the [MIT License](LICENSE)**, bridging the gap between expensive proprietary tools (Ansys STK + Solis, FreeFlyer, MATLAB/Simulink) and script-only astrodynamics libraries.

| Horizon | Target Capabilities & Engineering Standards |
| :--- | :--- |
| **Tier P0 — Space Environment & Physical Sizing** *(Implemented)* | Orbit-coupled Sun/eclipse/$\beta$, WMM2025 geomagnetic field, atmosphere, J2 secular/RK45 propagator, GG/Aero/SRP/Magnetic disturbances, RW gyroscopic coupling & zero-crossing, solar power & battery SoC, keep-out cones, geodetic target & sun pointing. |
| **Tier P1 — Closed-Loop 6-DOF AOCS** *(Implemented)* | 6-DOF RK4 plant, Star Tracker/IMU/Sun/Mag sensor suite, TRIAD/QUEST + 6-state MEKF, RW + MTQ ($\mathbf{m}\times\mathbf{B}$) + RCS actuators, B-dot/Eigenaxis/LQR controllers, ECSS-E-ST-60-30C mode state machine & FDIR. |
| **Tier P2 — ECSS Pointing Budgets, Mission Ops & Trade-Space** *(Next)* | **ECSS-E-ST-60-10C & ESSB-HB-E-003 Pointing Error Engineering**: time-domain separation of bias, drift, and jitter into APE, AKE, sliding-window RPE (exposure stability), PDE, and MPE at $2\sigma$/$3\sigma$ + optical **GSD & pixel smear** coupling; **Agile EO Multi-Target Tasking & Strip/Spot Scheduling**; **Ground Station Access & Link Budget** (AOS/LOS windows, elevation masks, Doppler, slant range, downlink data volume vs. onboard imaging buffer, AOI revisit & accumulated swath coverage); **Closed-Loop Monte Carlo & Multi-Objective Pareto Trade-Space** (parallel dispersion campaigns + Tornado/Spearman sensitivity + *Agility vs. Mass/Power* Pareto frontiers). |
| **Tier P3 — High-Fidelity Dynamics, Precision Geodesy & HIL** *(Ambitious)* | **Flexible Appendages & RW Micro-Vibration Jitter PSD** (Craig-Bampton / modal solar-array dynamics & wheel harmonic imbalance coupled to LOS); **Propellant Slosh** mechanical analogs; **Precision Geodesy** (IERS EOP `finals2000A.data`, IAU-2006/2000A GCRF$\leftrightarrow$ITRF, DEM terrain elevation); **Full Standards Interoperability** (STK `.e` ephemeris, CCSDS OEM/AEM import/export, arbitrary-frame `.a` export); **CMG / VSCMG Actuators** for ultra-agile slews; **SIL / HIL Real-Time Bridge** (UDP/Serial flight-software interface & C/Rust FSW code-gen); **Multi-Satellite Constellation & Formation-Flying** attitude coordination. |

---

> **Open-Source & Engineering Disclaimer**: Licensed under the MIT License ([LICENSE](LICENSE)). While the v4 engine now includes closed-loop 6-DOF AOCS dynamics and orbit-coupled physics, flight missions must always validate critical maneuvers against hardware-in-the-loop (HIL) benches and mission-specific qualification standards.
