# Master Implementation Prompt for Codex: STK Attitude Designer v4.0

> **INSTRUCTION FOR CODEX**:
> You are acting as the Principal Spacecraft Software Engineer and Numerical Astrodynamics Implementer.
> Your task is to implement the complete, production-ready **v4.0 upgrade** of `STK Attitude Designer`.
> This prompt is completely self-contained. It provides all mathematical derivations, algorithms, package architectures, dataclasses, file paths, GUI specifications, and acceptance tests required for execution.
>
> **CRITICAL CONSTRAINTS**:
> 1. **DO NOT BREAK EXISTING TESTS**: All 184 existing unit and functional tests in `tests/` must continue to pass with 100% success.
> 2. **STRICT PYTHON 3.9 COMPATIBILITY**: The environment runs Python 3.9.4. Include `from __future__ import annotations` at the top of every new file. Avoid Python 3.10+ syntax (e.g. `match/case`, `kw_only=True` on dataclasses).
> 3. **MINIMAL DEPENDENCY SET**: Add ONLY `sgp4>=2.20` to runtime dependencies. Do NOT introduce `astropy`, `skyfield`, `pyproj`, `shapely`, or `cartopy`. All WGS84 geometry, ray-tracing, Bowring geodetics, and FMC pointing must be implemented in pure NumPy/SciPy.
> 4. **OFFLINE OPERATION**: The software must operate 100% offline without network calls or external tile server downloads.
> 5. **SCOPE BOUNDARY**: Implement FMC Slowdown Factor and FMC Ground Lock. Ground target tracking catalogs and revisit analysis are **EXPLICIT NON-GOALS / FUTURE WORK**.

---

## 1. System Architecture & Component Structure

The application evolves from an STK-dependent profile generator into a self-contained preliminary **Space Mission Geometry + Attitude + ADCS + Sensor Analysis Tool**. STK 13 `.a` export is retained as an export option.

### Feed-Forward Non-Circular Pipeline Sequence:
$$\text{Orbit Propagation} \longrightarrow \text{VVLH Frame} \longrightarrow \text{Programmed Attitude} \longrightarrow \text{WGS84 Ground Track} \longrightarrow \text{FMC Solver} \longrightarrow \text{Composed Attitude} \longrightarrow \text{Kinematic Extraction (Lie)} \longrightarrow \text{ADCS Feasibility} \longrightarrow \text{2D/3D Visualization}$$

### Target Repository Directory Layout:
```
src/attitude_designer/
├── geometry/
│   ├── __init__.py
│   ├── wgs84.py                 # Ellipsoid constants, quadratic ray intersection, Bowring geodetics
│   └── frames.py                # TEME, ECEF, VVLH frame builder, GMST rotation
├── orbit/
│   ├── __init__.py
│   ├── base.py                  # OrbitPropagator ABC
│   ├── sgp4_propagator.py       # SGP4 engine (sgp4 library wrapper + TEME->ECEF)
│   ├── keplerian_propagator.py  # Two-body analytical Keplerian propagator
│   └── presets.py               # SSO 561km, ISS 410km, Starlink, Molniya, GEO
├── sensor/
│   ├── __init__.py
│   ├── model.py                 # SensorDefinition, boundary ray generation, mounting
│   ├── footprint.py             # Ground footprint polygon, swath width, ground speed
│   └── presets.py               # Pushbroom, multispectral, framing presets
├── fmc/
│   ├── __init__.py
│   ├── solver.py                # FMC pointing law, quintic ramp, LOS inversion, composition
│   └── kinematics.py            # SO(3) Lie algebra matrix log rate and acceleration extraction
├── adcs/
│   ├── feasibility.py           # Upgrade: inverse dynamics, RW allocation, margins
│   └── optimizer.py             # 1D bisection search for max feasible slowdown s_max
├── models/
│   ├── __init__.py
│   ├── config.py                # OrbitDefinition, SensorDefinition, FMCConfig dataclasses
│   └── solution.py              # OrbitEphemeris, MissionGeometrySolution dataclasses
├── pipeline/
│   ├── __init__.py
│   └── mission_pipeline.py      # Master orchestrator connecting all domains
├── io/
│   ├── project_migration.py     # Backward-compatible .attproj.json schema v4.0.0 loader
│   └── stk_export.py            # Preserved and verified STK 13 .a and .e exporters
└── gui/
    ├── resources/
    │   └── basemap/
    │       └── coastlines_110m.npz # Embedded offline vector coastlines
    ├── widgets/
    │   ├── orbit_panel.py       # TLE validator, Keplerian inputs, orbit presets
    │   ├── sensor_panel.py      # FOV angles, mounting offsets, sensor presets
    │   ├── fmc_panel.py         # Mode toggle, slowdown slider, s_max button, badge
    │   └── map_2d_widget.py     # Matplotlib canvas with offline coastlines & dateline splitting
    ├── views/
    │   └── view_3d.py           # Upgraded PyVista view with WGS84 globe & optical frustum
    └── controllers/
        └── playback_controller.py # Synchronized clock driving 3D, 2D, and plot scrubbers
```

---

## 2. Core Mathematical Formulations & Implementations

### 2.1 WGS84 Geometry & Closed-Form Ray Intersection (`geometry/wgs84.py`)
- **Ellipsoid Constants**:
  $a = 6378137.0\text{ m}$, $f = 1 / 298.257223563$, $b = a(1 - f) \approx 6356752.314245179\text{ m}$.
  $e^2 = 2f - f^2 \approx 0.00669437999014$, $e'^2 = \frac{a^2 - b^2}{b^2} \approx 0.00673949674228$.
- **Ray-Ellipsoid Quadratic Intersection**:
  Given satellite position $\mathbf{s} = [s_x, s_y, s_z]^T$ and unit ray $\hat{\mathbf{u}} = [u_x, u_y, u_z]^T$ in ECEF:
  $$A = \frac{u_x^2 + u_y^2}{a^2} + \frac{u_z^2}{b^2}, \quad B = 2\left(\frac{s_x u_x + s_y u_y}{a^2} + \frac{s_z u_z}{b^2}\right), \quad C = \frac{s_x^2 + s_y^2}{a^2} + \frac{s_z^2}{b^2} - 1.0$$
  - If $B \ge 0.0$, ray points away from Earth $\implies$ return `None`.
  - Discriminant: $\Delta = B^2 - 4AC$.
  - If $\Delta < 0.0$, ray misses Earth limb $\implies$ return `None`.
  - First intersection distance: $d = \frac{-B - \sqrt{\Delta}}{2A}$.
  - If $d \le 0.0$, return `None`.
  - Ground intercept in ECEF: $\mathbf{p}_{\text{ground}} = \mathbf{s} + d \hat{\mathbf{u}}$.
- **Bowring's Geodetic Conversion (ECEF $\to$ Lat, Lon, Alt)**:
  $p = \sqrt{x^2 + y^2}$. If $p < 10^{-6}\text{ m}$ (polar branch): $\lambda = 0, \phi = \frac{\pi}{2}\operatorname{sign}(z), h = |z| - b$.
  Else:
  $$\lambda = \operatorname{atan2}(y, x), \quad \theta = \operatorname{atan2}(z \cdot a, \, p \cdot b)$$
  $$\phi = \operatorname{atan2}(z + e'^2 b \sin^3\theta, \, p - e^2 a \cos^3\theta)$$
  $$N(\phi) = \frac{a}{\sqrt{1 - e^2 \sin^2\phi}}, \quad h = \frac{p}{\cos\phi} - N(\phi) \quad (\text{or } \frac{z}{\sin\phi} - N(1-e^2) \text{ if } |\phi| \ge 45^\circ)$$

### 2.2 Coordinate Transformations & VVLH Construction (`geometry/frames.py`)
- **GMST Sidereal Time**:
  $T_0 = (JD - 2451545.0) / 36525.0$.
  $\theta_{\text{sec}} = 24110.54841 + 8640184.812866 T_0 + 0.093104 T_0^2 - 6.2\times 10^{-6} T_0^3$.
  $\theta_{\text{GMST}} = (\theta_{\text{sec}} \pmod{86400}) / 86400 \times 2\pi\text{ rad}$.
- **TEME to ECEF**:
  $\mathbf{r}_{\text{ECEF}} = \mathbf{R}_z(\theta_{\text{GMST}}) \mathbf{r}_{\text{TEME}}$.
  $\mathbf{v}_{\text{ECEF}} = \mathbf{R}_z(\theta_{\text{GMST}}) \mathbf{v}_{\text{TEME}} - \boldsymbol{\omega}_\oplus \times \mathbf{r}_{\text{ECEF}}$ where $\boldsymbol{\omega}_\oplus = [0, 0, 7.2921150\times 10^{-5}]^T\text{ rad/s}$.
- **VVLH Local Orbital Triad**:
  $$\hat{\mathbf{z}}_{\text{vvlh}} = -\frac{\mathbf{r}_{\text{ECEF}}}{\|\mathbf{r}_{\text{ECEF}}\|}, \quad \hat{\mathbf{y}}_{\text{vvlh}} = \frac{\mathbf{v}_{\text{ECEF}} \times \mathbf{r}_{\text{ECEF}}}{\|\mathbf{v}_{\text{ECEF}} \times \mathbf{r}_{\text{ECEF}}\|}, \quad \hat{\mathbf{x}}_{\text{vvlh}} = \hat{\mathbf{y}}_{\text{vvlh}} \times \hat{\mathbf{z}}_{\text{vvlh}}$$
  Rotation matrix from ECEF to VVLH: $\mathbf{R}_{\text{ECEF}\to\text{VVLH}} = [\hat{\mathbf{x}}_{\text{vvlh}}^T; \, \hat{\mathbf{y}}_{\text{vvlh}}^T; \, \hat{\mathbf{z}}_{\text{vvlh}}^T]$.

### 2.3 Orbit Propagation (`orbit/`)
- **SGP4 Propagator**:
  Use `from sgp4.api import Satrec, WGS72`.
  Initialize with `Satrec.twoline2rv(line1, line2)`.
  Vectorized propagation over Julian Dates $(jd, fr)$.
  Transform output $(\mathbf{r}_{\text{TEME}}, \mathbf{v}_{\text{TEME}})$ to ECEF via `geometry/frames.py`.
- **Keplerian Propagator**:
  Two-body propagation. Solve Kepler's equation $M = E - e \sin E$ using Newton-Raphson to tolerance $10^{-12}$.
  Compute true anomaly $\nu = 2 \operatorname{atan2}(\sqrt{1+e}\sin(E/2), \sqrt{1-e}\cos(E/2))$.
  Compute state vector in orbital plane and rotate to ECEF using $(\Omega, i, \omega)$.

### 2.4 Sensor Optics & Footprint (`sensor/`)
- **Rectangular FOV**:
  Half-angles $\theta_x = \text{FOV}_x / 2$, $\theta_y = \text{FOV}_y / 2$.
  Boresight: $\hat{\mathbf{u}}_0 = [0, 0, 1]^T$.
  4 Corner rays: $\mathbf{v}_i = [\pm \tan\theta_x, \pm \tan\theta_y, 1]^T / \|\dots\|$.
- **Conical FOV**:
  Half-cone $\gamma = \text{FOV}_{\text{cone}} / 2$.
  $N$ perimeter rays: $[\sin\gamma \cos\alpha_k, \sin\gamma \sin\alpha_k, \cos\gamma]^T$.
- Transform rays to ECEF: $\hat{\mathbf{u}}_{\text{ECEF}} = \mathbf{R}_{\text{VVLH}\to\text{ECEF}} \mathbf{R}_{\text{body}\to\text{VVLH}} \mathbf{R}_{\text{mount}} \hat{\mathbf{u}}_{\text{sensor}}$.
- Intersect with WGS84 to produce ground footprint polygon.
- Compute instantaneous across-track swath width and along-track footprint length.

### 2.5 FMC Vector Pointing Law & Kinematics (`fmc/`)
- **Ramp Blending**:
  Quintic minimum-jerk polynomial $\sigma(u) = 10u^3 - 15u^4 + 6u^5$ with $u = (t - t_{\text{start}}) / t_{\text{ramp}}$.
  Smoothly scales slowdown parameter $s_{\text{eff}}(t) \in [0, s]$.
- **Retarded Timeline**:
  $$\tau(t) = t_{\text{start}} + \int_{t_{\text{start}}}^t (1 - s_{\text{eff}}(t')) \, dt'$$
- **Desired Ground Intercept**:
  $\mathbf{p}_{\text{des}}(t) = \mathbf{p}_{\text{nom}}(\tau(t))$ by interpolating along the nominal ground track curve $\mathcal{C}_{\text{nom}}$.
  *(When mode is Ground Lock $s=1.0$, $\mathbf{p}_{\text{des}}(t) \equiv \mathbf{p}_{\text{nom}}(t_{\text{start}}) = \text{const}$).*
- **LOS Inversion & Correction Rotation**:
  $$\hat{\mathbf{u}}_{\text{los, ECEF}}(t) = \frac{\mathbf{p}_{\text{des}}(t) - \mathbf{s}(t)}{\|\mathbf{p}_{\text{des}}(t) - \mathbf{s}(t)\|}$$
  Transform desired LOS into programmed body frame:
  $$\hat{\mathbf{u}}_{\text{los, prog}}(t) = \mathbf{R}_{\text{prog}}(t) \, \mathbf{R}_{\text{ECEF}\to\text{VVLH}}(t) \, \hat{\mathbf{u}}_{\text{los, ECEF}}(t)$$
  Compute minimal rotation $\mathbf{q}_{\text{fmc}}$ rotating $\hat{\mathbf{b}}_0 = [0, 0, 1]^T$ into $\hat{\mathbf{u}}_{\text{los, prog}}$.
- **Attitude Composition**:
  $$\mathbf{R}_{\text{final}}(t) = \mathbf{R}_{\text{fmc}}(t) \, \mathbf{R}_{\text{prog}}(t)$$
- **Kinematic Extraction via $SO(3)$ Lie Algebra**:
  $$\Delta \mathbf{q}(t_k) = \mathbf{q}_{\text{final}}^{-1}(t_k) \otimes \mathbf{q}_{\text{final}}(t_{k+1})$$
  $$\boldsymbol{\omega}_{\text{body}}(t_k) = \frac{\Delta \Phi}{\Delta t \cdot \sin(\Delta \Phi / 2)} [\Delta q_x, \Delta q_y, \Delta q_z]^T$$
  Angular acceleration $\dot{\boldsymbol{\omega}}_{\text{body}}(t_k)$ via central differences.

### 2.6 ADCS Inverse Dynamics & Margin Sizing (`adcs/`)
- Inverse Dynamics:
  $$\mathbf{T}_{\text{req}}(t) = \mathbf{I}_{\text{sat}} \dot{\boldsymbol{\omega}}(t) + \boldsymbol{\omega}(t) \times (\mathbf{I}_{\text{sat}} \boldsymbol{\omega}(t) + \mathbf{h}_w(t))$$
- Reaction Wheel Pseudo-Inverse Allocation:
  $$\boldsymbol{\tau}_w(t) = -\mathbf{A}^T (\mathbf{A} \mathbf{A}^T)^{-1} \mathbf{T}_{\text{req}}(t)$$
- Integrate wheel momentum $h_{w, j}(t)$ and wheel speeds $\Omega_{w, j}(t) = \frac{h_{w, j}}{I_w} \frac{60}{2\pi}\text{ RPM}$.
- Compute margins: $M_\tau = (1 - |\tau| / \tau_{\max}) \times 100\%$, $M_h = (1 - |h| / h_{\max}) \times 100\%$, $M_\Omega = (1 - |\Omega| / \Omega_{\max}) \times 100\%$.
- 1D Bisection Search: Automatically solve for $s_{\max} \in [0, 1]$ maintaining margin $\ge 15\%$.

### 2.7 2D Map & Dateline Splitting (`gui/widgets/map_2d_widget.py`)
- Equirectangular projection with embedded offline Natural Earth coastlines (`coastlines_110m.npz`).
- Dateline split: detect $|\lambda_{k+1} - \lambda_k| > 180^\circ$. Split ground track and footprint polygons cleanly at $\pm 180^\circ$ meridian without drawing horizontal streaks.

---

## 3. Mandatory Acceptance Scenarios to Verify

Codex must verify the implementation against these 5 concrete scenarios:

1. **Scenario 1: Nominal Baseline (SSO 561 km Nadir)**:
   - Orbit: $h = 561\text{ km}$, circular, $i = 97.60^\circ$. Sensor: Pushbroom $1.5^\circ \times 0.5^\circ$. FMC: Off.
   - Assert: Swath width $= 14.69 \pm 0.1\text{ km}$, Ground speed $= 7.02 \pm 0.05\text{ km/s}$, Torque $\approx 0\text{ N}\cdot\text{m}$.
2. **Scenario 2: Roll Scan $\pm 6^\circ$ + FMC Slowdown 70%**:
   - Orbit: SSO $561\text{ km}$. Sensor: Pushbroom $1.5^\circ \times 0.5^\circ$. Roll scan $\pm 6.0^\circ$ at $0.1\text{ Hz}$.
   - FMC: Mode Slowdown, $s = 0.70$, $t \in [15\text{ s}, 45\text{ s}]$, $t_{\text{ramp}} = 3.0\text{ s}$.
   - Assert: Along-track ground speed during steady hold $= 2.10 \pm 0.05\text{ km/s}$ ($30\% \pm 1\%$).
   - Assert: Roll scan amplitude preserved at $6.0^\circ \pm 0.05^\circ$.
   - Assert: Peak torque during ramp $\le 0.035\text{ N}\cdot\text{m} < 0.050\text{ N}\cdot\text{m}$. Status `FEASIBLE`.
3. **Scenario 3: FMC Ground Lock ($s = 1.0$)**:
   - Assert: Geographic drift of boresight ground intercept $< 0.10\text{ m}$ over $15\text{ s}$ dwell.
   - Assert: Ground speed $= 0.00 \pm 0.01\text{ m/s}$.
4. **Scenario 4: STK 13 Export Roundtrip**:
   - Export `.a` attitude file; verify STK 13 header syntax and quaternion unit norms.
5. **Scenario 5: Regression Baseline**:
   - Run `pytest tests/` $\implies$ all 184 original tests PASS with zero regressions.

---

## 4. Execution Directives for Codex

1. Follow the phases in `docs/design_v4/19_implementation_plan.md` sequentially.
2. Implement and test each mathematical domain in isolation before wiring into the GUI.
3. Keep all legacy v1–v3 project schemas compatible through `io/project_migration.py`.
4. Once completed, run the entire test suite and verify all acceptance scenarios.

