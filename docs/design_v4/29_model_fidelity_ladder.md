# 29 — Model Fidelity Ladder
**Document ID**: DES-V4-29
**Status**: Pre-Phase 8 Systems Review
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

## Fidelity Levels

Define four fidelity levels:
- **Level 0 — Conceptual**: Rules of thumb, order-of-magnitude estimates
- **Level 1 — Preliminary Engineering**: Analytical models, closed-form solutions, appropriate for feasibility studies and trade studies
- **Level 2 — Detailed Engineering**: Numerical models with validated physics, appropriate for preliminary design
- **Level 3 — High Fidelity**: Flight-heritage algorithms, full EOP, numerical perturbations, hardware-in-the-loop

## Domain Fidelity Assessment

| Domain | Current Level | Justification | What's Missing for Next Level |
|---|---|---|---|
| Orbit Propagation (SGP4) | Level 1-2 | Uses validated sgp4 library matching Vallado reference. TLE-based, mean elements. Good for mission planning with recent TLEs. | Numerical propagator, maneuver planning. |
| Orbit Propagation (Keplerian) | Level 1 | Two-body only, no J2. Suitable for quick trades. | J2 secular, drag, SRP for Level 2. |
| Earth Orientation / Reference Frames | Level 1 | GMST rotation only (IAU-82). No polar motion, no UT1-UTC, no nutation. Consequence: Ground track accuracy ~hundreds of meters at equator. | Need EOP data (IERS finals), polar motion, UT1-UTC for Level 2. Full IAU-2006/2000A precession-nutation, ITRF realization for Level 3. |
| Sensor Geometry | Level 2 | Full WGS84 oblate ellipsoid ray intersection, exact quadratic solver, proper Bowring geodetics with <1µm accuracy. Rectangular and conical FOVs. Mounting offsets. Exact analytical geometry, no flat-Earth shortcuts. | Terrain intersection (DEM), atmospheric refraction, Earth curvature limb modeling, optical distortion for Level 3. |
| Attitude Profile Generation | Level 2 | 6 kinematic profiles (linear, half-cosine, bang-bang, bang-coast-bang, quintic, S-curve). Proper C0/C1/C2 continuity. Timeline stitching with constraint validation. Custom CSV input. | Closed-loop attitude control simulation, reaction wheel controller model, PID/LQR gains for Level 3. |
| Forward Motion Compensation (FMC) | Level 2 | Physically derived pointing law, SO(3) composition, quintic C2 transitions, along-track selectivity, Ground Lock with capture. Validated against analytical predictions. | Closed-loop FMC controller, real-time ground target tracking, atmospheric refraction compensation for Level 3. |
| ADCS Feasibility | Level 1-2 | Open-loop inverse dynamics, no control loop. Euler equations without wheel gyroscopic feedback. Pseudoinverse allocation without null-space. Strengths: Proper 3D Euler equations, correct kinematic extraction from SO(3), validated margins. | Add wheel gyroscopic coupling. Add bounded LP allocation for Level 2. Closed-loop controller simulation, Monte Carlo pointing accuracy for Level 3. |
| Reaction Wheel Model | Level 1 | Linear torque/momentum/RPM model. Constant inertia. No friction, no internal dynamics. | Friction torque model, current-torque map, thermal derating for Level 2. Hardware-specific torque curves, jitter PSD model for Level 3. |
| Ground Geometry | Level 2 | Full WGS84 ellipsoid, proper geodetic conversions, instantaneous footprint metrics. | No accumulated coverage polygon, no GIS overlay, no terrain. DEM intersection, atmospheric path length, polygon union coverage for Level 3. |
| Visualization (Phase 7 — Not Yet Implemented) | Level 0 | Only v3 spacecraft CAD viewer exists. No 2D map, no 3D Earth view. (Designed for Level 1-2: 2D equirectangular map with offline coastlines, 3D WGS84 globe with orbit and frustum). | Satellite imagery texture, DEM terrain rendering, shadow/eclipse visualization for Level 2-3. |
| STK Export | Level 1 | Exports programmed attitude only. STK 13 format validated. | Export FMC-corrected final attitude. Export ephemeris (.e file) for Level 2. CCSDS AEM standard export, CCSDS OEM ephemeris for Level 3. |
| Disturbance Torques | Level 0-1 | Only user-configured constant and sinusoidal disturbances. Missing: Gravity gradient, aerodynamic drag torque, solar radiation pressure, magnetic dipole (all documented in wiki ch.10 but NOT implemented). | Gravity gradient from orbit, simplified aerodynamic torque for Level 2. IGRF magnetic field model, detailed aero coefficient database for Level 3. |

## Visual Summary

```text
                        Level 0    Level 1    Level 2    Level 3
Orbit (SGP4)                       ████████████
Orbit (Keplerian)                  ████████
Earth Frames                       ████████
Sensor Geometry                               ████████████
Attitude Profiles                             ████████████
FMC Pointing                                  ████████████
ADCS Feasibility                   ████████████
RW Model                           ████████
Ground Geometry                               ████████████
Visualization          ████████
STK Export                         ████████
Disturbances           ████████████
```

## Key Takeaways

The application is strongest in **Geometry** (Level 2) and weakest in **Visualization** (Level 0) and **Disturbances** (Level 0-1).

The program should not be presented as a high-fidelity ADCS simulation; rather, it is a **preliminary engineering design and feasibility tool**. Its precise geometrical formulations—such as exact analytical geometry, proper WGS84 oblate ellipsoid intersections, and strictly valid SO(3) attitude composition—make it highly robust for mission planning, coverage analysis, and preliminary ADCS sizing. However, it lacks the closed-loop control modeling, external disturbance models, and high-fidelity environmental perturbations necessary for detailed flight software validation or operational simulation.
