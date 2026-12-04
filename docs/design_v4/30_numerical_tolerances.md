# 30 — Numerical Tolerance Register
**Document ID**: DES-V4-30
**Status**: Pre-Phase 8 Systems Review
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

This document catalogs EVERY numerical tolerance found in the codebase. Do NOT change any tolerances — only document them.

## Production Code Tolerances

| # | Quantity | Tolerance | Units | File:Line | Reason | Test Using It |
|---|---|---|---|---|---|---|
| 1 | SO(3) Orthogonality (MissionSolution) | atol=1e-12, rtol=0 | - | domain/mission.py | Validates body_to_vvlh @ transpose ≈ I(3) | test_mission_pipeline.py |
| 2 | Quaternion Normalization (MissionSolution) | atol=1e-10, rtol=0 | - | domain/mission.py | Validates \|\|q\|\| ≈ 1.0 | test_mission_pipeline.py |
| 3 | SO(3) Matrix Validity | atol=1e-14, rtol=0 | - | geometry/frames.py:86 | Validates R @ R.T ≈ I(3) for VVLH construction | test_reference_frames.py |
| 4 | VVLH Singularity Detection | norm < 1e-12 | - | geometry/frames.py:114 | Prevents VVLH construction when r × v ≈ 0 | test_reference_frames.py |
| 5 | Ray-Ellipsoid Discriminant | np.finfo(float).eps * 8.0 (≈1.78e-15) | - | geometry/wgs84.py:152 | Numerical threshold for quadratic discriminant near-zero detection | test_wgs84_geometry.py |
| 6 | Timebase Alignment (sensor footprint) | atol=1e-12 | seconds | geometry/sensor_footprint.py:188 | Enforces exact match between orbit and attitude sample times | test_sensor_footprint.py |
| 7 | Event Time Matching (pipeline) | atol=1e-10 | seconds | pipeline/mission_pipeline.py:48 | _sample_index() event lookup matching | test_mission_pipeline.py |
| 8 | Pseudoinverse rcond | 1e-10 | - | adcs/allocation.py:81 | Moore-Penrose pseudoinverse truncation for RW allocation matrix | test_wheel_presets.py, test_adcs_feasibility.py |
| 9 | STK Quaternion Normalization | atol=1e-8 | - | stk/attitude_writer.py:44 | Export guard: ensures quaternions are unit before writing .a file | test_io_export.py |
| 10 | Kepler Equation Convergence | 1e-13 | rad | orbit/keplerian_propagator.py:42 | Newton-Raphson iteration stops when \|correction\| < 1e-13 | test_orbit_propagation.py |
| 11 | ADCS Margin Bounds | 1e-12 and 1e-9 | - | adcs/optimizer.py | Search continuity checks for s_max optimization | test_adcs_feasibility.py |
| 12 | ADCS Time Step Minimum | 1e-3 | seconds | adcs/optimization.py | Minimum time step clamp for integration | test_adcs.py |
| 13 | Limit Violation Threshold (export dialog) | 1e-6 | - | ui/export_dialog.py:322 | Exceeded = val > limit + 1e-6 | test_gui.py |
| 14 | Maneuver Boundary Jump Checks | 1e-6 / 1e-6 | deg / deg/s | engine/timeline.py | Velocity/position jump errors between stitched programmatic maneuvers | test_timeline.py, test_final_timeline_matrix.py |

## Test-Side Tolerances

| # | Quantity | Tolerance | Units | File |
|---|---|---|---|---|
| 15 | Vanguard SGP4 position | atol=1e-5 (1 cm) | km | test_orbit_propagation.py |
| 15b| Vanguard SGP4 velocity | atol=1e-8 | km/s | test_orbit_propagation.py |
| 16 | Keplerian energy conservation | < 1e-12 | relative | test_orbit_propagation.py |
| 17 | GMST ERFA reference | abs=1e-12 | rad | test_reference_frames.py |
| 18 | Bowring roundtrip | < 1e-6 (1 µm) | m | test_wgs84_geometry.py |
| 19 | Nadir swath width | abs=0.10 | km | test_sensor_footprint.py |
| 20 | FMC speed ratio | abs=0.01 | - | test_fmc_solver.py |
| 21 | Ground Lock drift | < 0.1 | m | test_fmc_solver.py |
| 22 | SO(3) composition | atol=1e-14 | - | test_fmc_solver.py |
| 23 | Rigid body torque | atol=1e-15 | Nm | test_adcs_feasibility.py |
| 24 | Quaternion export norm | < 1e-12 | - | test_io_export.py |
| 25 | s_max bracket | ≤ 0.01 | - | test_adcs_feasibility.py |

## Analysis

### 1. Inconsistent Pairings
Are any tolerances inconsistently paired? Yes. The production code check for STK Quaternion Normalization is at `1e-8`, whereas the test `test_io_export.py` checks for `< 1e-12`.

### 2. Magic Numbers vs Named Constants
Are there "magic numbers" that should be named constants? Yes. The tolerances are largely defined inline as magic numbers (e.g. `1e-10` in pseudoinverse, `1e-12` in timebase alignment). These could be converted to named constants.

### 3. Tolerance Hierarchy
Which tolerances are tighter vs looser and why?
- **Matrix operations** (SO(3) matrix validity) are extremely tight (`1e-14`, `1e-12`) because numerical instability can rapidly compound through sequential matrix multiplications.
- **Quaternion operations** (validation at `1e-10`, export guard at `1e-8`) have looser tolerances. The cascading tolerance chain is intentional: quaternion normalization accumulates more numerical error than matrix orthogonality.
- **Root-finding and iterations** (Kepler at `1e-13`) are very tight to ensure convergence accuracy. It is tighter than needed but harmless (Newton-Raphson converges in 3-4 iterations regardless).
- **Time bounds** (ADCS step min at `1e-3`) are relatively loose to ensure computational efficiency over long integrations.
- **Pseudo-inverse rcond** (`1e-10`) is the same magnitude as the pipeline event matching tolerance. These serve different purposes and the coincidence may be confusing.

### 4. Recommendations for Standardization
- Standardize all SO(3) and quaternion normalization checks.
- Document reasons explicitly next to named constants in the codebase.
- Extract common tolerances into named constants or a shared configurations/constants file.
- Re-align test tolerances to be more consistent with production thresholds.
