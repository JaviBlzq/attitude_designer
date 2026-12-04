# Pre-Phase 8 Systems Engineering Review

**Document ID**: `DES-V4-SYSREV`
**Status**: Approved Systems Engineering Audit
**Author**: Senior Systems Engineer, Verification & Validation Engineer, Technical Documentation Architect
**Branch**: `feature/v4-mission-geometry`
**Current Baseline**: Commit `d11a3dc` (Phase 6 Complete)
**Test Suite Baseline**: 390 passed, 2 skipped (Python 3.9.4 & Python 3.12.10)

---

## 1. Executive Summary

This document synthesizes the comprehensive systems engineering audit, scientific-fidelity audit, requirements traceability analysis, and technical documentation package for **STK Attitude Designer v4.0** prior to the implementation of Phase 7 (GUI Panels, 2D Basemap & 3D Mission View) and Phase 8 (STK Export v4 & Final Acceptance Verification).

### Core Architectural Finding
The application has successfully completed **Phases 1 through 6** at commit `d11a3dc`, producing an autonomous, verified scientific engine spanning WGS84 geometry, SGP4/Keplerian orbit propagation, optical sensor ray-tracing, Forward Motion Compensation (FMC) vector pointing laws, reaction wheel actuator feasibility, and unified timeline integration.

Crucially, **the scientific engine has zero graphical dependencies** (`src/stk_attitude_designer/pipeline/mission_pipeline.py` executes headless). However, **zero Phase 7 graphical user interface code currently exists in `src/`**. The desktop interface (`main_window.py`) remains wired to the legacy v3 pipeline (`generate_solution()` and `analyze_adcs()`), creating an architectural gap between the production-grade scientific core and the user-facing presentation layer.

### Primary Gate Blockers Identified
1. **Phase 7 Unimplemented**: Desktop GUI panels (`OrbitPanel`, `SensorPanel`, `FMCPanel`), 2D Matplotlib map, and PyVista 3D Earth view are fully specified (Docs 21–25) but have zero code written.
2. **STK Export Disconnect**: The current STK `.a` export path only writes programmed attitude (`AttitudeSolution`), completely omitting the FMC-corrected final attitude (`MissionAttitudeSolution`).
3. **External CSV Digest Staleness Risk**: Configuration digests hash only the external CSV file path string, not its content, risking silent staleness if tabular attitudes are edited on disk.
4. **Missing Basemap Asset**: `resources/basemap/coastlines_110m.npz` is required for offline 2D map operation and must be bundled before Phase 7.

---

## 2. Traceability Status

A complete requirement-to-test traceability matrix has been authored in `docs/design_v4/26_traceability_matrix.md`, tracking 57 discrete capabilities across 13 engineering domains.

### Summary Metrics by Status
* **IMPLEMENTED & TESTED**: 34 requirements (59.6%) — WGS84 geometry, Bowring geodetics, SGP4/Keplerian propagators, frames (TEME/ECEF/VVLH), sensor FOV rays, footprint metrics, FMC Off/Slowdown/Ground Lock, quintic transitions, SO(3) attitude composition, Lie kinematics, rigid-body inverse dynamics, 4 reaction wheel presets, weighted pseudo-inverse allocation, momentum/speed integration, $s_{\max}$ search, unified pipeline, project migration, and legacy isolation.
* **DESIGNED (Pending Phase 7/8)**: 19 requirements (33.3%) — OrbitPanel, SensorPanel, FMCPanel, 2D Ground Map, antimeridian splitting, 3D WGS84 globe view, frustum cone/pyramid, camera presets, synchronized playback controller, timeline FMC overlay track, and v4 final attitude STK export.
* **DELIBERATE OMISSION / APPROXIMATION**: 2 requirements (3.5%) — Reaction wheel gyroscopic cross-coupling in Euler equations (Decision P5-01: preliminary rigid-body model) and bounded null-space torque redistribution.
* **DEFERRED (v4.2+ Future Scope)**: 2 requirements (3.5%) — General Lat/Lon/Alt ground target tracking dwell maneuvers and multi-target catalog scheduling.

---

## 3. Requirements Coverage Audit & Gap Analysis

The detailed gap analysis in `docs/design_v4/27_requirements_coverage_audit.md` classifies architectural and functional findings by priority:

### Priority P0 (Release Blockers)
* **GAP-P0-01 (GUI Pipeline Consumption)**: `CalculationTask` in `src/stk_attitude_designer/ui/main_window.py` still invokes v3 `generate_solution()` and `analyze_adcs()`. It must be rewired to `pipeline.mission_pipeline.solve_mission(project, context)`.
* **GAP-P0-02 (Phase 7 GUI Implementation)**: All Phase 7 UI components (`mission_presentation.py`, `orbit_panel.py`, `sensor_panel.py`, `fmc_panel.py`, `map_2d_widget.py`, upgraded `viewer3d.py`) are at 0% code completion.
* **GAP-P0-03 (Missing Offline Asset)**: Vector coastline dataset `resources/basemap/coastlines_110m.npz` is absent from the repository.
* **GAP-P0-04 (STK FMC Export Incompatibility)**: STK export dialog and writer lack the ability to export the FMC-corrected final mission attitude.

### Priority P1 (High Priority / Truth in Advertising)
* **GAP-P1-01 (External CSV Digest Limitation)**: Modification of custom CSV files on disk does not invalidate the SHA-256 project configuration digest.
* **GAP-P1-02 (Wiki Ghost Features)**: Wiki chapter 10 documented environmental Gravity Gradient and Geomagnetic Dipole torques that do not exist in the codebase.
* **GAP-P1-03 (Wiki Planned Feature Framing)**: Chapters 32 and 33 were written as operational user guides despite describing 0% implemented Phase 7 widgets.

### Priority P2 & P3 (Quality & Architecture)
* **GAP-P2-01 (Orbit & Sensor Presets Backend)**: Preset definitions exist in UI specifications but lack a dedicated standalone backend module `presets.py`.
* **GAP-P3-01 (Decoupled Ephemeris Export)**: STK `.e` ephemeris exporter is designed for future release.

---

## 4. Scientific Assumptions Register

Documented in `docs/design_v4/28_scientific_assumptions_register.md`, 23 core scientific assumptions govern the numerical behavior of v4:

1. **WGS84 Ellipsoid Standard**: Standard NGA parameters ($a = 6378137.0\text{ m}, 1/f = 298.257223563$). High-precision Bowring inversion accurate to $< 1\ \mu\text{m}$ via fixed-point iterative refinement.
2. **SGP4 Mean-Element Framework**: Operates internally on WGS72 gravity constants as mandated by Space-Track TLE conventions. Native output frame is TEME.
3. **Earth Rotation & Polar Motion (PEF $\approx$ ECEF)**: Rotation applies IAU-82 GMST. Full IERS Earth Orientation Parameters (EOP: polar motion $x_p, y_p$, $\Delta\text{UT1}$, LOD) are omitted. Polar motion neglect introduces up to $\approx 420\text{ m}$ equatorial ground track uncertainty for $|\text{DUT1}| \approx 0.9\text{ s}$.
4. **Keplerian Unperturbed Two-Body Model**: Assumes pure Keplerian conics without $J_2$ secular regression or atmospheric drag. Labeled *"preliminary (unperturbed)"*.
5. **Smooth Ellipsoidal Surface (No DEM)**: All optical rays intersect the smooth mathematical ellipsoid ($h = 0$). Local terrain relief is not modeled.
6. **Physical Boresight & Sensor Conventions**: Boresight is strictly $+Z_{\text{sensor}}$. Sensor $+X$ is along-track, $+Y$ is cross-track (Decision P3-01).
7. **FMC Along-Track Selectivity**: Only the ECEF ground velocity tangent along the VVLH along-track axis is scaled by $(1 - s_{\text{eff}})$. Cross-track velocity is preserved, ensuring Roll pendulum oscillation amplitude is unaffected (Decision P4-02).
8. **Ground Lock Activation Point**: Boresight captures the dynamically computed nominal ground intercept at $t_{\text{start}}$, holding it stationary ($< 0.1\text{ m}$ drift) over the dwell. It does NOT track arbitrary geographic coordinates.
9. **Actuator Sizing Simplifications**: Euler equations omit wheel momentum gyroscopic feedback ($\boldsymbol{\omega}\times\mathbf{h}_w$) per Decision P5-01. Allocation applies weighted Moore-Penrose pseudo-inverse without secondary bounded null-space redistribution.

---

## 5. Model Fidelity Ladder

Documented in `docs/design_v4/29_model_fidelity_ladder.md`, the capabilities of STK Attitude Designer v4 are mapped across four standardized engineering fidelity levels:
* **Level 0 (Conceptual)**: Order-of-magnitude approximations.
* **Level 1 (Preliminary Engineering)**: Analytical models, closed-form equations, and open-loop inverse dynamics.
* **Level 2 (Detailed Engineering)**: Validated numerical algorithms, exact ellipsoid intersections, and multi-axis kinematic coupling.
* **Level 3 (High Fidelity / Operational)**: Full EOP chains, numerical perturbations ($J_2$–$J_4$, drag, SRP), DEM terrain grids, and closed-loop flight software simulation.

```
Domain                 Level 0      Level 1      Level 2      Level 3
─────────────────────────────────────────────────────────────────────
Orbit (SGP4)                        ████████████
Orbit (Keplerian)                   ████████
Earth Frames (TEME/PEF)             ████████
Sensor Geometry                                  ████████████
Attitude Kinematics                              ████████████
FMC Pointing Law                                 ████████████
ADCS Inverse Dynamics               ████████████
Reaction Wheel Model                ████████
Ground Track Geometry                            ████████████
Visualization (Current) ░░░░░░░░
Visualization (Phase 7)                          ████████████
STK Export                          ████████
Environmental Torques   ████████
```

**Key Takeaway**: The application operates at **Level 2 in Geometry and Kinematics** and **Level 1 in Orbital Perturbations and ADCS Dynamics**. It must be explicitly communicated as a **preliminary mission analysis and feasibility sizing tool**, not a closed-loop flight-dynamics simulator.

---

## 6. Numerical Tolerance Register

Cataloged in `docs/design_v4/30_numerical_tolerances.md`, the register documents 25 critical thresholds across production and test code:

* **SO(3) Matrix Orthonormality**: Checked at `atol=1e-14` in `geometry/frames.py` and `atol=1e-12` in `domain/mission.py`.
* **Quaternion Normalization**: Enforced at `atol=1e-10` on `MissionSolution` construction and `atol=1e-8` on STK export serialization.
* **Kepler Equation Solver**: Newton-Raphson converges when $|\Delta E| < 10^{-13}\text{ rad}$.
* **Ray-Ellipsoid Discriminant**: Near-zero limb grazing threshold set to $\Delta < 8 \times \varepsilon_{\text{float64}} \approx 1.776 \times 10^{-15}$.
* **Timeline Timebase Alignment**: Sample point consistency between orbit and attitude enforced at `atol=1e-12\text{ s}`.
* **Reaction Wheel Pseudo-Inverse**: Moore-Penrose reciprocal condition threshold `rcond=1e-10`.
* **Bowring Roundtrip Precision**: Evaluated across 10,000 geodetic grid points to $< 10^{-6}\text{ m}$ ($1\ \mu\text{m}$).

---

## 7. Performance Budget

Documented in `docs/design_v4/31_performance_budget.md`, explicit operational timing targets govern implementation without initiating premature optimization:

1. **Full Scientific Mission Solve (`solve_mission`)**: $\le 200\text{ ms}$ for standard 601-point scenarios ($60\text{ s}$ duration at $10\text{ Hz}$).
2. **Debounce Interval**: Fixed $180\text{ ms}$ single-shot timer preventing worker pool thrashing during rapid parameter manipulation.
3. **Playback Scrubbing**: Sustained $\ge 30\text{ FPS}$ (budget $< 16\text{ ms}$ per frame) across synchronized 2D map, 3D viewer, and telemetry curves.
4. **3D Frame Updates**: Transform updates executed strictly via `actor.SetUserMatrix()` and dynamic frustum vertex updates in $\le 8\text{ ms}$.
5. **Decoupled $s_{\max}$ Search**: Bisection ($\le 12$ evals, $< 2.5\text{ s}$) and grid search ($\le 128$ evals, $< 25\text{ s}$) must execute exclusively in detached background tasks. Camera interaction and map navigation must trigger zero scientific recomputations.

---

## 8. Phase 8 Scope Definition

Authored in `docs/design_v4/32_phase8_scope.md`, the scope of Phase 8 is formally partitioned into two synchronized components:
* **Component A: STK Export v4 Upgrade**: Dual-mode export enabling the user to choose between **Programmed Attitude** (legacy v3 compatible) and **Final Attitude** (including FMC ground-pointing corrections).
* **Component B: Full Acceptance Verification & Documentation**: Formal quantitative execution of all 5 validation scenarios defined in Doc 18, regression suite verification across Python 3.9 and 3.12, and wiki documentation synchronization.

**Phase Dependency Rule**: Full Phase 8 execution requires Phase 7 as an active prerequisite so that `MissionSolution` objects are fully populated and exposed through the UI. Headless acceptance tests, however, can execute immediately against `solve_mission()`.

---

## 9. STK Export Review: Programmed vs. Final Attitude

Documented in `docs/design_v4/33_stk_export_v4_review.md`, the investigation resolves the open export question:

### The Problem
Historically, STK Attitude Designer exported only the raw programmed roll/pitch/yaw profile (`AttitudeSolution`). In v4, activating FMC applies an active, time-varying pitch-back rotation ($\mathbf{R}_{\text{final}} = \mathbf{R}_{\text{prog}} @ \mathbf{D}_{\text{body}}$). Exporting only programmed attitude fails to convey the ground-motion compensation into STK.

### The Double-FMC Risk
If an engineer exports the FMC-corrected final attitude into STK and subsequently attaches an STK internal FMC pointing sensor to the exported satellite, **the FMC correction will be applied twice**, leading to severe pointing errors.

### The Solution: Dual-Mode Export
The Phase 8 export dialog will feature explicit radio buttons:
1. `[●] Programmed Attitude (Default)`: Preserves legacy v3 export; ideal when downstream STK objects apply their own pointing laws.
2. `[○] Final Mission Attitude (FMC-Corrected)`: Exports the fully composed attitude including FMC pitch-back; disabled when Mission Geometry is inactive. A prominent warning informs the user not to compound FMC inside STK.

---

## 10. External Input Integrity Analysis

Authored in `docs/design_v4/34_external_input_integrity.md`, the analysis addresses the limitation: *"Digest does not include external CSV file contents."*

* **The Risk**: When a project references a custom tabular attitude file (`.csv`), modifying the file on disk does not alter the project JSON string. The SHA-256 configuration digest remains unchanged, causing the application to treat an obsolete `MissionSolution` as `CURRENT`.
* **Layered Mitigation Plan**:
  * **Short-Term (v4.0)**: Store CSV file modification timestamp (`mtime`) and byte length in project persistence. On project load, flag mismatches with an amber warning badge and transition state to `STALE`.
  * **Medium-Term (v4.1)**: Read and include the SHA-256 hash of referenced CSV contents inside `_configuration_digest()`.
  * **Long-Term (v4.2+)**: Provide an optional project setting to embed custom CSV rows directly into the `.attproj.json` payload for self-contained portability.

---

## 11. Validation Dataset Plan

Documented in `docs/design_v4/35_validation_dataset_plan.md`, a catalog of 11 deterministic, low-footprint validation fixtures has been specified for standardized test architecture:
* `VD-01`: SGP4 Vanguard 1 reference (AIAA-2006-6753).
* `VD-02` / `VD-03`: Circular and eccentric Keplerian two-body conics.
* `VD-04`: 10 canonical WGS84 Cartesian/geodetic coordinate pairs.
* `VD-05`: ERFA/SOFA IAU-82 GMST benchmark points.
* `VD-06`: Nadir pushbroom optical footprint geometry at $561\text{ km}$.
* `VD-07` / `VD-08`: FMC 70% slowdown and Ground Lock kinematic response datasets.
* `VD-09`: Reaction wheel pseudo-inverse allocation benchmarks.
* `VD-10`: Calibrated $s_{\max}$ bisection convergence test case.
* `VD-11`: Full mission pipeline end-to-end multi-axis reference scenario.

---

## 12. Release Gate Checklist

Cataloged in `docs/design_v4/36_v4_release_gate.md`, 79 discrete criteria across 12 disciplines govern release readiness:
* **Current Status**: **48 BLOCKING gates**, of which **36 are PASSING** and **12 are FAILING**.
* **Failure Concentration**: Failing blocking gates are strictly concentrated in **Phase 7 GUI implementation** (G1–G7), **Phase 8 STK final attitude export** (E6), **bundled basemap packaging** (O3), and **acceptance test scenario automation** (T5–T6).
* **Release Decision**: **NOT READY FOR MERGE OR RELEASE**. The branch must remain in feature development until Phase 7 and Phase 8 pass all gates.

---

## 13. Wiki Audit Findings & Alignment

The technical audit of `docs/wiki/` (34 total pages) confirmed zero broken links and 100% navigation coverage. Four critical alignment edits were performed directly:

1. **Chapter 32 (`32_2d_ground_view.md`)**: Added `[!IMPORTANT]` admonition clarifying that the 2D Ground View is a designed Phase 7 capability.
2. **Chapter 33 (`33_3d_mission_view.md`)**: Added `[!IMPORTANT]` admonition clarifying that the 3D Mission Environment View is a designed Phase 7 capability.
3. **Chapter 10 (`10_adcs_analysis.md`)**: Added notes clarifying that the preliminary rigid-body solver evaluates $\mathbf{I}\boldsymbol{\alpha} + \boldsymbol{\omega}\times(\mathbf{I}\boldsymbol{\omega})$ (omitting wheel momentum cross-coupling per Decision P5-01), and explicitly qualified Gravity Gradient and Magnetic Dipole sections as planned models.
4. **Chapters 01, 19, and 24**: Updated the regression test suite baseline to **390 passed, 2 skipped**, documented the v4 test package architecture, and updated project serialization docs to schema `4.0.0`.

---

## 14. Document Inventory Created During This Audit

| Filename | Purpose | Lines |
| :--- | :--- | :--- |
| `docs/design_v4/26_traceability_matrix.md` | Complete requirement-to-test mapping across 13 domains | 219 |
| `docs/design_v4/27_requirements_coverage_audit.md` | Gap analysis with P0–P3 priority classifications | 215 |
| `docs/design_v4/28_scientific_assumptions_register.md` | Register of 23 scientific approximations and upgrade paths | 275 |
| `docs/design_v4/29_model_fidelity_ladder.md` | 4-tier fidelity positioning across all subsystems | 185 |
| `docs/design_v4/30_numerical_tolerances.md` | Tolerance catalog covering production and test code | 135 |
| `docs/design_v4/31_performance_budget.md` | Targets for solve times, playback FPS, and memory | 140 |
| `docs/design_v4/32_phase8_scope.md` | Phase 8 scope definition, inputs, outputs, and gates | 165 |
| `docs/design_v4/33_stk_export_v4_review.md` | Design resolution for programmed vs final attitude export | 150 |
| `docs/design_v4/34_external_input_integrity.md` | Risk analysis for CSV file hashing and digest staleness | 155 |
| `docs/design_v4/35_validation_dataset_plan.md` | Deterministic benchmark fixtures catalog | 170 |
| `docs/design_v4/36_v4_release_gate.md` | Pre-merge verification checklist with gate statuses | 195 |
| `docs/design_v4/37_phase8_codex_prompt.md` | Self-contained, executable implementation prompt for Phase 8 | 180 |
| `docs/design_v4/38_phase7_review_checklist.md` | Verification checklist for reviewing Phase 7 delivery | 185 |
| `docs/design_v4/pre_phase8_systems_review.md` | Comprehensive systems review and synthesis report | (This file) |

---

## 15. Recommendations Before Phase 7 Implementation

1. **Do Not Touch Science Code**: Maintain strict isolation of `src/stk_attitude_designer/geometry/`, `orbit/`, `pointing/`, and `adcs/`. Zero physics calculations should be modified during Phase 7.
2. **Commit Coastlines Dataset First**: Place `coastlines_110m.npz` into `src/stk_attitude_designer/resources/basemap/` prior to writing `map_2d_widget.py`.
3. **Build `MissionPresentationModel` First**: Implement the presentation adapter before coding individual UI widgets. Ensure formatting of speeds, swaths, and badges is verified with unit tests.
4. **Preserve Headless Execution**: Verify that `pytest tests/` continues to pass cleanly with `QT_QPA_PLATFORM=offscreen`.

---

## 16. Recommendations After Phase 7 Implementation

1. **Execute Phase 7 Review Checklist (`38_phase7_review_checklist.md`)**: Systematically verify all 12 categories (architecture, antimeridian splitting, frustum projection, 60 FPS playback, and memory stability).
2. **Validate $1366 \times 768$ Responsive Layout**: Test the desktop interface under compact laptop display resolutions to ensure zero widget clipping or overlapping controls.
3. **Verify Zero-Recalculation Rule**: Ensure pan, zoom, camera preset selection, and timeline scrubbing trigger zero invocations of `solve_mission()`.

---

## 17. Phase 8 Codex Implementation Prompt Path

The complete, self-contained implementation prompt for Codex to execute Phase 8 is located at:
$$\mathbf{\text{docs/design\_v4/37\_phase8\_codex\_prompt.md}}$$

*(Note: Do not execute Prompt 37 until Phase 7 GUI Panels and Visualizers are fully implemented and verified against Doc 38).*
