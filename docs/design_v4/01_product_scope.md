# STK Attitude Designer v4.0 — Product Scope & Vision

**Document ID**: `DES-V4-01`  
**Status**: Approved Specification  
**Target Release**: v4.0.0  
**Authors**: Senior Space Mission Analysis Engineer, Scientific Software Architect  

---

## 1. Executive Product Vision

The core mission of **STK Attitude Designer** is expanding from a standalone spacecraft attitude maneuver sequencer into a unified, self-contained:

$$\mathbf{\text{SPACE MISSION GEOMETRY + ATTITUDE + ADCS + SENSOR ANALYSIS TOOL}}$$

Historically, attitude design tools operated in an abstract local orbital frame without true Earth geometry, orbit propagation, or sensor footprint projection. Engineers were forced to export attitude ephemeris files into commercial astrodynamics packages (such as Ansys STK) merely to observe the sensor footprint sweep across the Earth or evaluate ground motion.

In **v4.0.0**, the application natively integrates:
1. **High-Fidelity WGS84 Earth Modeling**: Full oblate ellipsoid surface geometry with closed-form ray intersection.
2. **Dual Orbit Propagation Engines**: High-precision TLE propagation via SGP4 and analytical two-body Keplerian propagation.
3. **Sensor Projection & Ground Footprint**: Ray-traced rectangular and conical sensor field-of-view (FOV) projection onto WGS84.
4. **Forward Motion Compensation (FMC / IMC)**: Physically derived pointing laws for ground speed slowdown and ground-point lock.
5. **Coupled ADCS Actuator Feasibility**: Real-time evaluation of whether reaction wheels can deliver the torques and momentum required by combined attitude programs and FMC laws.
6. **Synchronized 2D Geographic Map & 3D Earth Mission Views**: Unified time scrubbing across orbit, attitude, footprint, and ADCS telemetry.

> [!IMPORTANT]
> **STK Decoupling Principle**: Ansys STK is **no longer the center of the product**. STK 13 `.a` export is preserved as a high-fidelity external interoperability format, but all visualization, geometry, footprint mapping, FMC solving, and ADCS feasibility are 100% self-contained and run offline without requiring STK.

---

## 2. Hard Scope Boundaries (MUST / SHOULD / FUTURE)

To guarantee software quality and prevent scope creep, capabilities are strictly partitioned into prioritized tiers:

```mermaid
graph TD
    subgraph MUST ["Tier 1: MUST Implement in v4.0.0 (Core Scope)"]
        M1[WGS84 Oblate Ellipsoid & Ray-Tracing]
        M2[SGP4/TLE Orbit Propagation]
        M3[Keplerian Two-Body Orbit Propagator Fallback]
        M4[Standard Coordinate Frames: TEME, ECEF, VVLH, Body, Sensor]
        M5[Rectangular Sensor Model & Corner Ray Footprint]
        M6[2D Equirectangular Map with Ground Track & Footprint]
        M7[3D Earth Mission Viewer with Orbit & FOV Frustum]
        M8[FMC Pointing Law: Off, Slowdown Factor s, Ground Lock]
        M9[FMC + Roll Pendulum Attitude Composition]
        M10[Reaction Wheel Feasibility & Margin Metrics for FMC]
        M11[Project Persistence Migration: attproj.json v4.0]
        M12[Exhaustive Test Suite: Analytical, Frame, & GUI Tests]
    end

    subgraph SHOULD ["Tier 2: SHOULD Implement in v4.0 / v4.1 (High Value)"]
        S1[Circular / Conical FOV Footprint]
        S2[Historical Footprint Trail with Persistence Length]
        S3[Simple Geodetic Box AOI Coverage Percentage]
        S4[Maximum Feasible Slowdown Factor s_max Calculation]
        S5[Line Scanner / Pushbroom Visual Representation]
    end

    subgraph FUTURE ["Tier 3: Explicit Non-Goals / Reserved for v4.2+"]
        F1[Ground Target Pointing Law: User Lat/Lon Targets]
        F2[Multi-Target Scheduling & Catalog Optimization]
        F3[Ground Station Contact & Access Intervals]
        F4[High-Precision Numerical Orbit Perturbations: J2-J4, Drag, SRP]
        F5[Digital Elevation Models: SRTM/DEM Terrain Intersection]
        F6[Full Complex Polygon Geospatial Overlay Analysis]
    end

    MUST --> SHOULD
    SHOULD --> FUTURE
```

---

## 3. Explicit Non-Goals for v4.0.0

The following capabilities are **explicitly excluded** from the v4.0.0 release:

1. **User-Selected Ground Target Tracking**:
   * *Non-Goal*: The user cannot click a city or enter target coordinates (e.g. $40.4168^\circ\text{ N}, 3.7038^\circ\text{ W}$) to synthesize a target-tracking dwell maneuver.
   * *Architecture Reservation*: The architecture defines an abstract `PointingLaw` base class, reserving the `GroundTargetTrackingLaw` interface for seamless future extension without refactoring.
2. **Target Catalogs & Revisit Planning**:
   * No multi-point target queues, automatic slew-to-target sequencing, or constellation revisit analysis.
3. **High-Fidelity Orbit Perturbations**:
   * SGP4 already models mean Earth gravity, lunisolar gravitational perturbations, and atmospheric drag for TLEs. The Keplerian propagator is explicitly labeled *"Keplerian two-body propagation — preliminary"* and will not incorporate J2 numerical perturbation integrators in this release.
4. **Terrain Elevation / DEM Models**:
   * All surface intersections are calculated against the smooth WGS84 mathematical ellipsoid ($h = 0$). High-resolution digital elevation models (SRTM/COPERNICUS) are out of scope.

---

## 4. Preservation of Existing Capabilities

All capabilities present in STK Attitude Designer v3.0 must remain fully functional, uncompromised, and backward-compatible:
* Sequential and legacy absolute attitude programming.
* Hold, Slew, Scan, and Custom tabular maneuvers.
* All 6 kinematic profile generators (Linear, Half-Cosine, Bang-Bang, Bang-Coast-Bang, Quintic, 7-Phase S-Curve).
* Spacecraft mass, parametric geometry (Mode A), and manual 3x3 inertia matrix (Mode B).
* Reaction wheel models (4-wheel pyramid, orthogonal, custom vectors, allocation pseudo-inverse, controllability rank diagnostics).
* Preliminary ADCS dynamics (Euler inverse dynamics, disturbance torques, wheel torque/momentum/speed tracking).
* Maneuver optimization and Monte Carlo uncertainty propagation.
* STK 13 `.a` export with pre-export verification checklist.
* All existing 184 unit and GUI regression tests must pass without regression.

