# 15 — Verification, Validation & Automated Test Plan

## 1. Overview & Verification Strategy

To guarantee zero regressions in the existing attitude engineering capabilities while proving the mathematical precision of the new orbital, sensor, and FMC systems, `STK Attitude Designer v4.0` adopts a comprehensive 4-tier verification hierarchy:

```
  Tier 4: GUI & Workflow Integration Tests (PySide6 / Interactive Playback / Presets)
    ▲
  Tier 3: End-to-End Mission Pipeline Tests (SSO + Roll Scan + FMC 70% + RW Allocation)
    ▲
  Tier 2: Scientific & Mathematical Unit Benchmarks (WGS84, SGP4, Bowring, FMC Solver)
    ▲
  Tier 1: Regression Baseline (All 184 Existing Unit & Functional Tests MUST PASS)
```

---

## 2. Tier 1: Regression Baseline Suite

Before and after every codebase change, the existing test suite must pass with 100% success:
- **Test Command**: `pytest tests/ -v`
- **Current Passing Count**: 184 passed, 1 skipped.
- **Protected Capabilities**:
  - Hold, Slew, and Scan kinematics (sinusoidal, triangle, quintic, S-curve, bang-bang).
  - 3-axis Euler angle combinations and quaternion integrity.
  - Reaction wheel pseudo-inverse allocation and motor saturation checks.
  - Basic Analysis and Advanced Analysis UI flows.
  - STK 13 `.a` export format and syntax validation.

---

## 3. Tier 2: Scientific & Mathematical Unit Benchmarks

### 3.1 Orbit Propagation (`tests/unit/test_orbit_propagation.py`)
1. **SGP4 ISS Benchmark (Vallado Test Case)**:
   - Input: Official Vallado AIAA 2006-6753 ISS TLE.
   - Propagate to $t = +24\text{ hours}$.
   - Acceptance: Difference from Vallado benchmark ephemeris $< 1.0\times 10^{-5}\text{ km}$ ($< 10\text{ mm}$).
2. **Two-Body Keplerian Energy Conservation**:
   - Propagate eccentric orbit ($e = 0.5$, $a = 15000\text{ km}$) for 5 full revolutions.
   - Compute specific orbital energy: $\mathcal{E}(t) = \frac{v^2(t)}{2} - \frac{\mu}{r(t)}$.
   - Acceptance: $\max_t |\mathcal{E}(t) - \mathcal{E}(0)| / |\mathcal{E}(0)| < 10^{-12}$.
3. **Orbital Angular Momentum Conservation**:
   - Compute $\mathbf{h}(t) = \mathbf{r}(t) \times \mathbf{v}(t)$.
   - Acceptance: $\|\mathbf{h}(t) - \mathbf{h}(0)\| / \|\mathbf{h}(0)\| < 10^{-12}$.

### 3.2 Reference Frames (`tests/unit/test_reference_frames.py`)
1. **VVLH Basis Orthonormality**:
   - For arbitrary elliptic state $(\mathbf{r}, \mathbf{v})$, verify $\mathbf{R}_{\text{VVLH}} \mathbf{R}_{\text{VVLH}}^T = \mathbf{I}_{3\times 3}$ and $\det(\mathbf{R}_{\text{VVLH}}) = 1.0$.
   - Acceptance: $|\det(\mathbf{R}) - 1.0| < 10^{-14}$.
2. **TEME to ECEF Velocity Transport**:
   - Position $\mathbf{r} = [42164\text{ km}, 0, 0]^T$ (GEO radius), $\mathbf{v}_{\text{TEME}} = [0, \omega_\oplus r, 0]^T$.
   - Transform to ECEF.
   - Acceptance: $\|\mathbf{v}_{\text{ECEF}}\| < 10^{-4}\text{ m/s}$ (stationary in ECEF).

### 3.3 WGS84 & Ground Geometry (`tests/unit/test_wgs84_geometry.py`)
1. **Analytical Nadir Ray Intersection**:
   - Sat at $(6938137\text{ m}, 0, 0)$, Ray $(-1, 0, 0)$.
   - Expected Intercept: $(6378137\text{ m}, 0, 0)$, Slant Range $= 560\text{ km}$, $\text{lat} = 0^\circ, \text{lon} = 0^\circ$.
   - Acceptance: Position error $< 1\text{ mm}$, Slant range error $< 1\text{ mm}$.
2. **Polar Nadir Intersection**:
   - Sat at $(0, 0, 6916752.314\text{ m})$, Ray $(0, 0, -1)$.
   - Expected Intercept: $(0, 0, 6356752.314\text{ m})$, $\text{lat} = 90^\circ, \text{lon} = 0^\circ$.
   - Acceptance: Position error $< 1\text{ mm}$.
3. **Bowring Roundtrip Precision**:
   - Convert grid of $10,000$ points spanning latitudes $[-89^\circ, +89^\circ]$, longitudes $[-180^\circ, +180^\circ]$, and altitudes $[0, 2000\text{ km}]$.
   - Roundtrip: $(x, y, z) \to (\phi, \lambda, h) \to (x', y', z')$.
   - Acceptance: $\max \|(x', y', z') - (x, y, z)\| < 1.0\times 10^{-6}\text{ m}$ ($< 1\text{ \mu m}$).
4. **Horizon Limb Grazing & Space Miss**:
   - Ray directed at tangent angle $\implies$ discriminant $\Delta \ge 0$.
   - Ray directed away from Earth ($+X$) $\implies$ returns `None`.

### 3.4 FMC Solver & Kinematics (`tests/unit/test_fmc_solver.py`)
1. **FMC Off Invariance**:
   - Run profile with `mode = "off"`.
   - Acceptance: $\mathbf{R}_{\text{final}}(t) \equiv \mathbf{R}_{\text{prog}}(t)$ for all $t$.
2. **Ground Lock Stationarity ($s = 1.0$)**:
   - 30-second FMC active window in SSO orbit.
   - Acceptance: Total geographic drift of boresight ground intercept $\|\mathbf{p}_{\text{ground}}(t) - \mathbf{p}_0\| < 10\text{ cm}$.
3. **Slowdown Velocity Reduction ($s = 0.70$)**:
   - 30-second window in SSO orbit.
   - Nominal nadir ground speed: $v_{\text{nom}} \approx 7020\text{ m/s}$.
   - Acceptance: Average ground speed during hold window $v_{\text{fmc}} \in [2080, 2130]\text{ m/s}$ (exactly $30\% \pm 1\%$).
4. **Lie Algebra Angular Rates**:
   - Test against analytical pure roll oscillation $\phi(t) = 6^\circ \sin(\omega t)$.
   - Acceptance: Difference between $SO(3)$ log extracted body rate $p(t)$ and analytical derivative $< 1.0\times 10^{-6}\text{ rad/s}$.
5. **Quintic Ramp Continuity**:
   - Verify that body angular acceleration $\dot{\boldsymbol{\omega}}(t)$ contains zero step discontinuities at $t_{\text{start}}$ and $t_{\text{end}}$.

### 3.5 ADCS Feasibility (`tests/unit/test_adcs_feasibility.py`)
1. **Pyramid Allocation Torques**:
   - Commanded torque $\mathbf{T}_{\text{req}} = [0, 0.05, 0]^T\text{ N}\cdot\text{m}$.
   - Verify $\mathbf{A} \boldsymbol{\tau}_w = -\mathbf{T}_{\text{req}}$.
   - Acceptance: Residual error $< 10^{-14}\text{ N}\cdot\text{m}$.
2. **Momentum Accumulation**:
   - Constant pitch acceleration for $10\text{ s}$.
   - Acceptance: Integrated wheel momentum matches theoretical angular impulse $\int T \, dt$ to $< 10^{-6}\text{ N}\cdot\text{m}\cdot\text{s}$.
3. **Bisection Search for $s_{\max}$**:
   - Sizing problem with wheel capacity $1.0\text{ N}\cdot\text{m}\cdot\text{s}$.
   - Acceptance: Solver converges to within $\pm 0.01$ of theoretical saturation boundary.

---

## 4. Tier 3: End-to-End Mission Pipeline Integration

The flagship integration test verifies that all 7 decoupled domains function harmoniously:

```python
def test_full_mission_pipeline_sso_fmc():
    """End-to-end integration test: SSO orbit, pushbroom sensor, roll scan, FMC 70%."""
    # 1. Define Orbit (SSO 561 km)
    orbit_def = OrbitDefinition(
        orbit_type=OrbitType.KEPLERIAN,
        keplerian=KeplerianElements(semi_major_axis_km=6939.137, inclination_deg=97.6),
        duration_s=60.0, step_s=0.1
    )
    # 2. Define Sensor (Pushbroom 1.5 deg x 0.5 deg)
    sensor_def = SensorDefinition(fov_cross_track_deg=1.5, fov_along_track_deg=0.5)
    
    # 3. Define Attitude Program (Roll scan +/- 6 deg at 0.1 Hz)
    timeline = Timeline(segments=[
        HoldSegment(duration_s=10.0),
        SinusoidalScanSegment(duration_s=40.0, axis="ROLL", amplitude_deg=6.0, freq_hz=0.1),
        HoldSegment(duration_s=10.0),
    ])
    
    # 4. Define FMC (70% slowdown between t=15s and t=45s)
    fmc_cfg = FMCConfig(enabled=True, mode=FMCMode.SLOWDOWN, slowdown_factor=0.70, t_start=15.0, t_end=45.0)
    
    # 5. Execute Pipeline
    solution = run_mission_geometry_pipeline(orbit_def, sensor_def, timeline, fmc_cfg)
    
    # 6. Assertions
    assert len(solution.ephemeris.time_s) == 601
    assert solution.adcs.is_feasible is True
    assert solution.geometry.ground_speed_km_s[250] < 2.5  # Ground speed slowed down
    assert np.max(np.abs(solution.attitude.euler_angles_deg[:, 0])) >= 5.9  # Roll scan preserved
```

---

## 5. Tier 4: GUI, Visualization & Dateline Tests

1. **Dateline Splitter Verification**:
   - Generate artificial ground track passing through $(0^\circ, 179.5^\circ) \to (0^\circ, -179.5^\circ)$.
   - Verify line is split into two disjoint segments without drawing horizontal cross-map streaks.
2. **Project File Backward Compatibility**:
   - Automatically load fixture projects from v1, v2, and v3.
   - Verify they parse into valid `MissionGeometrySolution` objects without throwing exceptions.
3. **Interactive Playback Responsiveness**:
   - Scrub playback slider across 1,000 steps; verify memory footprint remains constant (zero memory leak).

