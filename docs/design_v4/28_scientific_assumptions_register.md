# 28 — Scientific Assumptions Register
**Document ID**: DES-V4-28
**Status**: Pre-Phase 8 Systems Review
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

This document details the scientific assumptions made in the STK Attitude Designer v4. It explicitly calls out the rationale, consequences, and upgrade paths for various physical and mathematical models used in the system.

---

## 1. Geodesy & Astrodynamics

### A1: WGS84 Constants
- **Assumption**: Uses NGA WGS84 standard constants (a=6378137.0m, 1/f=298.257223563)
- **Reason**: Industry standard for GNSS, EO, and mission planning
- **Current Consequence**: Consistent with GPS and all modern EO mission analysis tools
- **Accuracy/Fidelity Implication**: Excellent. No upgrade needed.
- **When to Upgrade**: Never (standard is fixed)
- **Upgrade Path**: N/A

### A2: SGP4 Uses WGS72 Internally
- **Assumption**: SGP4 algorithm internally uses WGS72 gravity constants, not WGS84
- **Reason**: Space-Track TLEs are fitted using WGS72, so using WGS84 would introduce systematic errors
- **Current Consequence**: Position accuracy limited by TLE epoch freshness, not gravity model. SGP4 is a mean-element propagator.
- **Accuracy/Fidelity Implication**: Appropriate for preliminary mission analysis with recent TLEs
- **When to Upgrade**: When moving to SP3/CCSDS OEM ephemerides or numerical propagators
- **Upgrade Path**: Add numerical propagator with WGS84/EGM2008 gravity

### A3: TEME Semantics
- **Assumption**: TEME (True Equator Mean Equinox) is the native SGP4 output frame; Approximated as near-inertial; nutation/precession effects below <1 arcsec for practical missions
- **Reason**: Natural frame for sgp4 library output
- **Current Consequence**: Adequate for EO mission planning. Not suitable for deep-space navigation.
- **Accuracy/Fidelity Implication**: Near-inertial approximation is fully adequate for LEO EO purposes.
- **When to Upgrade**: When requiring GCRF/ICRF precision
- **Upgrade Path**: Add IAU 2006/2000A nutation-precession matrix chain (CIO-based or equinox-based)

### A4: Earth-Fixed Frame Fidelity (PEF ≈ ECEF)
- **Assumption**: TEME→ECEF uses only GMST rotation (no polar motion, no UT1-UTC correction, no LOD)
- **Reason**: Simplifies implementation; adequate for typical EO missions
- **Current Consequence**: Ground track error ≈ 465 m/s × DUT1 ≈ up to ~420m at equator for DUT1=0.9s
- **Accuracy/Fidelity Implication**: Preliminary. Acceptable for mission planning, not for precise geolocation.
- **When to Upgrade**: When sub-100m ground geolocation is required
- **Upgrade Path**: Incorporate IERS EOP data (finals2000A.data), apply polar motion Rx(-xp)Ry(-yp), use UT1 instead of UTC

### A5: GMST Approximation
- **Assumption**: Uses IAU-82 GMST polynomial (Vallado formulation with constant 67310.54841); No full GAST (Greenwich Apparent Sidereal Time)
- **Reason**: Validated against ERFA/SOFA to <1e-12 rad. Sufficient for mission planning.
- **Current Consequence**: Neglects equation of equinoxes (~1 arcsec). Negligible for EO.
- **Accuracy/Fidelity Implication**: High angular precision; minor sidereal omissions.
- **When to Upgrade**: When implementing GCRF↔ITRF full chain
- **Upgrade Path**: Add equation of equinoxes from IAU-2000A nutation model

### A6: No Full EOP (Earth Orientation Parameters)
- **Assumption**: No polar motion, no UT1-UTC, no LOD corrections applied
- **Reason**: Requires external data files and introduces operational dependency
- **Current Consequence**: See A4. Ground track shift up to ~420m.
- **Accuracy/Fidelity Implication**: Limits absolute spatial precision to ~0.5 km.
- **When to Upgrade**: For operational geolocation
- **Upgrade Path**: Download IERS finals2000A.data, interpolate xp/yp/dUT1

### A7: Keplerian Two-Body Only
- **Assumption**: Keplerian propagator solves only two-body Kepler equation (no perturbations)
- **Reason**: Provides exact analytical orbits for quick design iterations
- **Current Consequence**: No secular drift (no J2 RAAN regression, no argument of perigee drift). Orbit shape is static.
- **Accuracy/Fidelity Implication**: Level 1 (preliminary engineering). Not suitable for mission timeline >1 orbit.
- **When to Upgrade**: When J2 secular/long-period effects matter (RAAN, argument of perigee)
- **Upgrade Path**: Add J2 secular propagator (analytical) or RK78 numerical integrator with geopotential

### A8: No J2 Perturbation
- **Assumption**: J2 oblateness perturbation not modeled in Keplerian propagator; SGP4 DOES model mean J2 effects internally
- **Reason**: Limits complexity in purely analytical modes.
- **Current Consequence**: Keplerian orbits don't show RAAN regression or argument of perigee drift. SSO maintenance analysis not possible with Keplerian mode.
- **Accuracy/Fidelity Implication**: Loss of major long-term secular evolution in Keplerian model.
- **When to Upgrade**: Multi-orbit mission planning
- **Upgrade Path**: Incorporate J2 secular terms.

### A9: No Atmospheric Drag
- **Assumption**: No drag model in Keplerian propagator. SGP4 models mean drag via B* parameter.
- **Reason**: Avoids need for complex atmospheric density models.
- **Current Consequence**: No orbit decay prediction in Keplerian mode.
- **Accuracy/Fidelity Implication**: Sufficient for short duration; poor for lifetime analysis.
- **When to Upgrade**: LEO deorbit analysis or multi-year mission planning
- **Upgrade Path**: Add analytical drag decay or numerical integration with drag.

---

## 2. Geometry & Payloads

### A10: No Terrain Model
- **Assumption**: All intersections against smooth WGS84 ellipsoid (h=0); No DEM, no SRTM, no terrain elevation
- **Reason**: Computationally efficient and provides closed-form analytical intersections.
- **Current Consequence**: Flat Earth geometry at ground level. Footprint edge accuracy limited by terrain relief (~1-4 km typical mountain heights vs 14-80 km swaths = <5% error on swath boundary)
- **Accuracy/Fidelity Implication**: Acceptable for preliminary mission analysis
- **When to Upgrade**: For precise target acquisition over mountainous terrain
- **Upgrade Path**: Add SRTM/Copernicus DEM tile lookup; modify ray intersection to use DEM height grid

### A11: No Flat/Local Approximations
- **Assumption**: Uses full WGS84 oblate ellipsoid for ALL calculations (ray intersection, geodetics, surface normals); No small-angle or flat-Earth shortcuts
- **Reason**: Maintains rigor and global consistency.
- **Current Consequence**: Correct for all off-nadir angles and orbit altitudes. Good.
- **Accuracy/Fidelity Implication**: Superior fidelity.
- **When to Upgrade**: N/A (already at full ellipsoidal fidelity)
- **Upgrade Path**: N/A

### A12: Sensor Boresight Assumptions
- **Assumption**: Optical boresight is ALWAYS +Z_sensor = [0,0,1]^T; Sensor X along-track, Y cross-track (P3-01 correction); Mounting rotation via Euler 321 (yaw, pitch, roll)
- **Reason**: Standard pushbroom/framing camera convention
- **Current Consequence**: No support for off-axis or folded optical systems
- **Accuracy/Fidelity Implication**: Perfectly accurate for rigid orthogonal sensors.
- **When to Upgrade**: For specialized instrument geometries
- **Upgrade Path**: Add configurable directional vectors for internal optics.

### A13: Footprint Center Definition
- **Assumption**: Footprint center = boresight ground intercept; Footprint boundary = corner ray ground intercepts (rectangular: 4 corners, conical: N perimeter)
- **Reason**: Clear, robust, and computationally deterministic.
- **Current Consequence**: Center is not geometric centroid of footprint polygon
- **Accuracy/Fidelity Implication**: May offset center by small margins for highly oblique collections.
- **When to Upgrade**: For GSD or coverage calculations requiring polygon centroid
- **Upgrade Path**: Add polygon centroid solver.

### A14: FMC Along-Track Definition
- **Assumption**: Along-track is the ECEF ground velocity tangent vector projected onto VVLH frame; Only the along-track component of ground velocity is scaled by (1-s); Cross-track velocity is preserved (P4-02 correction)
- **Reason**: Matches the true continuous line-scan mechanics over ground.
- **Current Consequence**: Roll scan cross-track sweep is independent of FMC slowdown
- **Accuracy/Fidelity Implication**: High fidelity modeling of FMC operations.
- **When to Upgrade**: N/A (correct by design)
- **Upgrade Path**: N/A

### A15: Ground Lock Definition
- **Assumption**: Ground Lock captures the nominal boresight ground intercept at t_start; Holds this ECEF point exactly during settled dwell; Uses quintic C2 blending for entry/exit; NOT general target tracking (explicit non-goal)
- **Reason**: Limits complexity while satisfying simple staring requirements.
- **Current Consequence**: Can only lock to the dynamically computed nadir track point
- **Accuracy/Fidelity Implication**: Constrained to nadir-relative locks.
- **When to Upgrade**: v4.2+ for lat/lon target pointing
- **Upgrade Path**: Add coordinate-based target tracking loop.

---

## 3. ADCS & Dynamics

### A16: Quintic Transition Polynomial
- **Assumption**: Uses σ(u) = 10u³ - 15u⁴ + 6u⁵ (minimum jerk); Provides C2 continuity (position, velocity, acceleration continuous; jerk may be discontinuous at endpoints)
- **Reason**: Minimizes peak acceleration for given transition time
- **Current Consequence**: Smooth enough for typical RW-actuated satellites
- **Accuracy/Fidelity Implication**: Extremely predictable and stable profile.
- **When to Upgrade**: For CMG-actuated systems requiring C3 continuity
- **Upgrade Path**: Use 7th-order minimum snap polynomial.

### A17: Rigid Body Model
- **Assumption**: Spacecraft treated as rigid body with constant inertia tensor I_sat; No flexible appendage dynamics (solar arrays, antennas)
- **Reason**: Adequate for preliminary ADCS sizing
- **Current Consequence**: No structural mode coupling. Jitter analysis not possible.
- **Accuracy/Fidelity Implication**: Precludes structural-control interaction modeling.
- **When to Upgrade**: Detailed structural/controls co-design
- **Upgrade Path**: Add multi-body or modal representation.

### A18: No Wheel Gyroscopic Feedback
- **Assumption**: Euler equation uses I*α + ω×(Iω) only; Omits ω × h_w (wheel momentum gyroscopic coupling); P5-01 decision: Preliminary model
- **Reason**: Reduces equation complexity for preliminary sizing.
- **Current Consequence**: Underestimates required torque for high-speed wheel operations. Typical error <5% for LEO EO missions with moderate wheel speeds.
- **Accuracy/Fidelity Implication**: Minor torque underestimation at high wheel momentum.
- **When to Upgrade**: For high-agility missions with large reaction wheels
- **Upgrade Path**: Include Σ(h_w,j * a_j) in gyroscopic cross-product term

### A19: Pseudoinverse Allocation
- **Assumption**: Uses weighted Moore-Penrose pseudoinverse: inv_w @ pinv(A @ inv_w, rcond=1e-10); Minimizes weighted 2-norm of wheel torques
- **Reason**: Analytical, fast, well-understood
- **Current Consequence**: May not find feasible solutions when some wheels are near saturation (doesn't explore null-space)
- **Accuracy/Fidelity Implication**: Conservative but physically realizable limits.
- **When to Upgrade**: For operational flight software requiring guaranteed saturation avoidance
- **Upgrade Path**: Add bounded least-squares with null-space exploration (QP or LP)

### A20: No Bounded Null-Space Optimization
- **Assumption**: Allocation doesn't search the null-space for torque redistribution
- **Reason**: Simplicity of standard pseudo-inverse approach.
- **Current Consequence**: If pseudoinverse exceeds limits on one wheel, system reports saturation even if alternative allocations exist
- **Accuracy/Fidelity Implication**: Overly conservative on saturation margins.
- **When to Upgrade**: For flight software heritage
- **Upgrade Path**: Advanced optimization logic.

### A21: Momentum Integration (Trapezoidal)
- **Assumption**: Wheel momentum integrated via trapezoidal rule: h(k+1) = h(k) + 0.5*(τ(k)+τ(k+1))*dt
- **Reason**: Simple and stable numerical integration.
- **Current Consequence**: O(Δt²) accuracy. At 10 Hz (dt=0.1s), integration error negligible.
- **Accuracy/Fidelity Implication**: Accurate enough for design-stage time steps.
- **When to Upgrade**: For variable-step or stiff dynamics
- **Upgrade Path**: RK4 integration.

### A22: RPM Model
- **Assumption**: RPM = (h / I_wheel) * (60 / 2π); Assumes constant wheel inertia
- **Reason**: Direct physical conversion.
- **Current Consequence**: Exact for rigid wheels
- **Accuracy/Fidelity Implication**: Exact.
- **When to Upgrade**: N/A
- **Upgrade Path**: N/A

### A23: s_max Search Assumptions
- **Assumption**: Grid search with resolution 0.01, descending from s=1.0; ≤128 evaluations maximum; Non-monotonicity detected → falls back to full grid (P5-05); Margin target: 15% default
- **Reason**: Empirical balance between performance and exhaustiveness.
- **Current Consequence**: May miss feasibility islands narrower than 0.01
- **Accuracy/Fidelity Implication**: Margin calculations are accurate to within 1%.
- **When to Upgrade**: For fine-grained trade studies requiring <0.5% resolution
- **Upgrade Path**: Adaptive grid refinement or golden section search

---

## Assumptions Summary Table

| ID  | Category | Assumption Short Description | Upgrade Priority |
|:---|:---|:---|:---|
| **A1** | Geodesy & Astrodynamics | WGS84 Constants | N/A |
| **A2** | Geodesy & Astrodynamics | SGP4 Uses WGS72 Internally | Medium |
| **A3** | Geodesy & Astrodynamics | TEME Semantics | Medium |
| **A4** | Geodesy & Astrodynamics | Earth-Fixed Frame Fidelity (PEF ≈ ECEF) | High |
| **A5** | Geodesy & Astrodynamics | GMST Approximation | Low |
| **A6** | Geodesy & Astrodynamics | No Full EOP | High |
| **A7** | Geodesy & Astrodynamics | Keplerian Two-Body Only | High |
| **A8** | Geodesy & Astrodynamics | No J2 Perturbation (in Kepler mode) | High |
| **A9** | Geodesy & Astrodynamics | No Atmospheric Drag | Medium |
| **A10** | Geometry & Payloads | No Terrain Model (Smooth Ellipsoid) | Medium |
| **A11** | Geometry & Payloads | Full WGS84 Model (No Local Approximations) | N/A |
| **A12** | Geometry & Payloads | Sensor Boresight +Z Convention | Low |
| **A13** | Geometry & Payloads | Footprint Center Definition | Low |
| **A14** | Geometry & Payloads | FMC Along-Track Velocity | N/A |
| **A15** | Geometry & Payloads | Ground Lock Stare Mechanism | High |
| **A16** | ADCS & Dynamics | Quintic Transition Polynomial | Low |
| **A17** | ADCS & Dynamics | Rigid Body Model | Medium |
| **A18** | ADCS & Dynamics | No Wheel Gyroscopic Feedback | High |
| **A19** | ADCS & Dynamics | Pseudoinverse Torque Allocation | Medium |
| **A20** | ADCS & Dynamics | No Bounded Null-Space Optimization | Medium |
| **A21** | ADCS & Dynamics | Momentum Integration (Trapezoidal) | Low |
| **A22** | ADCS & Dynamics | Basic RPM Model | N/A |
| **A23** | ADCS & Dynamics | s_max Search Resolution (0.01 grid) | Low |
