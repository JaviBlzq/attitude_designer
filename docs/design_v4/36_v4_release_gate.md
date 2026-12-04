# 36 — v4.0 Release Gate Checklist
**Document ID**: DES-V4-36
**Status**: Final manual validation pending — NOT READY
**Branch**: feature/v4-mission-geometry
**Baseline**: fa2248c (Phase 8 complete) — 428 passed, 2 skipped

> [!IMPORTANT]
> This checklist is NOT marked as release-ready. It defines the criteria that must be satisfied before v4.0.0 can be merged and released.

## Gate Categories

Each item is classified:
- **BLOCKING**: Release CANNOT proceed without this
- **REQUIRED**: Must be completed for release quality
- **RECOMMENDED**: Should be done but not blocking

## 1. Science & Mathematics

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| S1 | WGS84 constants match NGA standard | ✅ PASS | BLOCKING |
| S2 | Bowring roundtrip < 1 µm (10k grid) | ✅ PASS | BLOCKING |
| S3 | SGP4 Vanguard benchmark < 0.01 m | ✅ PASS | BLOCKING |
| S4 | Kepler energy conservation < 1e-12 | ✅ PASS | BLOCKING |
| S5 | GMST matches ERFA within 1e-12 rad | ✅ PASS | BLOCKING |
| S6 | VVLH orthonormality < 1e-14 | ✅ PASS | BLOCKING |
| S7 | FMC 70% ground speed 2080-2130 m/s | ✅ PASS | BLOCKING |
| S8 | Ground Lock drift < 0.10 m | ✅ PASS | BLOCKING |
| S9 | Roll scan preserved ±6.0° under FMC | ✅ PASS | BLOCKING |
| S10 | Ramp acceleration < 0.0075 rad/s² | ✅ PASS | BLOCKING |
| S11 | RW allocation torque residual < 1e-14 Nm | ✅ PASS | BLOCKING |
| S12 | s_max convergence within ±0.01 | ✅ PASS | REQUIRED |
| S13 | Small wheels correctly FAIL (P5-04) | ✅ PASS | BLOCKING |
| S14 | SO(3) composition order correct (P4-03) | ✅ PASS | BLOCKING |

## 2. Tests

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| T1 | All existing tests pass (390+) | ✅ PASS (428/2) | BLOCKING |
| T2 | Python 3.9.4 full suite | ✅ PASS | BLOCKING |
| T3 | Python 3.12.10 full suite | ✅ PASS | BLOCKING |
| T4 | Zero test regressions from v3 baseline | ✅ PASS | BLOCKING |
| T5 | Phase 7 GUI tests pass | ✅ PASS | BLOCKING |
| T6 | Phase 8 acceptance scenarios 1-5 classified correctly | ✅ PASS: Scenario 2A verification PASS / mission feasibility FAIL; 2B PASS / PASS | BLOCKING |
| T7 | Offline test execution (no network) | ✅ PASS | REQUIRED |
| T8 | GUI tests at 1366×768 | ✅ PASS (headless layout) | REQUIRED |

## 3. GUI

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| G1 | OrbitPanel implemented | ✅ PASS | BLOCKING |
| G2 | SensorPanel implemented | ✅ PASS | BLOCKING |
| G3 | FMCPanel implemented | ✅ PASS | BLOCKING |
| G4 | MissionPresentationModel implemented | ✅ PASS | BLOCKING |
| G5 | CalculationTask calls solve_mission() | ✅ PASS | BLOCKING |
| G6 | 2D Ground Map renders | ✅ PASS (headless) | BLOCKING |
| G7 | 3D Mission View renders | ✅ PASS (headless contract) | BLOCKING |
| G8 | Timeline FMC overlay | ✅ PASS | REQUIRED |
| G9 | Basic/Advanced mode switching | ✅ PASS | REQUIRED |
| G10 | 1366×768 no overflow | ✅ PASS (headless layout) | REQUIRED |

## 4. Persistence & Migration

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| P1 | v1 project migration | ✅ PASS | BLOCKING |
| P2 | v2 project migration | ✅ PASS | BLOCKING |
| P3 | v3 project migration | ✅ PASS | BLOCKING |
| P4 | v4 roundtrip save/load | ✅ PASS | BLOCKING |
| P5 | Schema version 4.0.0 | ✅ PASS | BLOCKING |
| P6 | Legacy projects geometry-disabled | ✅ PASS | BLOCKING |
| P7 | SHA-256 configuration digest | ✅ PASS | REQUIRED |

## 5. STK Export

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| E1 | STK 13 .a header format | ✅ PASS | BLOCKING |
| E2 | Quaternion scalar-last convention | ✅ PASS | BLOCKING |
| E3 | Quaternion norm < 1e-6 | ✅ PASS | BLOCKING |
| E4 | Monotonic timestamps | ✅ PASS | BLOCKING |
| E5 | Export programmed attitude | ✅ PASS | BLOCKING |
| E6 | Export final (FMC) attitude | ✅ PASS (offline parser) | REQUIRED |
| E7 | Export dialog shows FMC option | ✅ PASS | REQUIRED |
| E8 | Double-FMC warning | ✅ PASS | RECOMMENDED |
| E9 | Programmed and Final files import/play correctly in native STK 13 | ⏳ PENDING USER EXECUTION — [Doc 40](40_stk13_native_validation.md) | BLOCKING |

## 6. Offline Operation

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| O1 | Zero network calls in science | ✅ PASS | BLOCKING |
| O2 | Offline help catalog | ✅ PASS | REQUIRED |
| O3 | Bundled coastlines asset | ✅ PASS | BLOCKING |
| O4 | Bundled spacecraft model | ✅ PASS | REQUIRED |
| O5 | No external tile server dependencies | ✅ BY DESIGN | BLOCKING |

## 7. Documentation

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| D1 | Design docs 01-25 complete | ✅ COMPLETE | REQUIRED |
| D2 | Implementation progress updated | ✅ COMPLETE | REQUIRED |
| D3 | Wiki test counts updated | ✅ PASS (428/2) | REQUIRED |
| D4 | Wiki schema docs updated | ✅ PASS (v4.0.0) | REQUIRED |
| D5 | Wiki ghost features corrected | ✅ PASS | REQUIRED |
| D6 | Wiki Phase 7 status badges | ✅ PASS | REQUIRED |
| D7 | mkdocs build --strict passes | ✅ PASS | BLOCKING |
| D8 | Pre-Phase 8 systems review complete | ✅ THIS DOCUMENT | REQUIRED |

## 8. Build & Packaging

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| B1 | pip install succeeds | ✅ PASS | BLOCKING |
| B2 | sgp4>=2.20 in dependencies | ✅ PASS | BLOCKING |
| B3 | PyInstaller build succeeds | ❓ NOT VERIFIED | RECOMMENDED |
| B4 | from __future__ import annotations | ✅ PASS (v4 modules) | REQUIRED |
| B5 | No forbidden dependencies (astropy, cartopy, etc.) | ✅ PASS | BLOCKING |

## 9. Performance

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| PF1 | solve_mission() < 200 ms | ⚪ DEFERRED PERFORMANCE CHARACTERIZATION | RECOMMENDED |
| PF2 | 3D playback ≥30 FPS | ⏳ PENDING PHYSICAL GPU — [Doc 39](39_physical_gui_validation.md) | BLOCKING |
| PF3 | 2D map scrubbing ≥30 FPS | ⏳ PENDING PHYSICAL DISPLAY — [Doc 39](39_physical_gui_validation.md) | BLOCKING |
| PF4 | Debounce prevents rapid recalc | ✅ PASS (180ms) | REQUIRED |
| PF5 | s_max background-only | ✅ PASS (P6-06) | REQUIRED |

## 10. Warnings & Logs

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| W1 | Structured warning/error events | ✅ PASS | REQUIRED |
| W2 | No unhandled exceptions in pipeline | ✅ PASS (PARTIAL_ERROR) | BLOCKING |
| W3 | Ground Lock conflict warning | ✅ PASS | REQUIRED |
| W4 | Controllability loss error | ✅ PASS | REQUIRED |
| W5 | Off-nadir limit warning | ✅ PASS | REQUIRED |

## 11. State Machine

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| SM1 | SolutionState lifecycle correct | ✅ PASS | BLOCKING |
| SM2 | Stale worker rejection | ✅ PASS | BLOCKING |
| SM3 | Export disabled when STALE/ERROR | ✅ PASS | BLOCKING |
| SM4 | v4 tri-state badges rendering | ✅ PASS | REQUIRED |

## 12. Manual Workflows

| # | Gate | Status | Classification |
|:---|:---|:---|:---|
| MW1 | Application/layout and nominal views | ⏳ PENDING — Doc 39 A–L | BLOCKING |
| MW2 | Playback, cameras and layers | ⏳ PENDING — Doc 39 M–R | BLOCKING |
| MW3 | Shared state, recalculation and resource stress | ⏳ PENDING — Doc 39 S–V | BLOCKING |
| MW4 | Actuator saturation classification | ✅ PASS — Scenario 2A automated regression | REQUIRED |
| MW5 | Parameter/model synchronization | ✅ PASS headless; physical confirmation in Doc 39 S | REQUIRED |
| MW6 | Scrubbing stress | ⏳ PENDING — Doc 39 N and V | RECOMMENDED |

## Final gate summary

| Gate group | State | Release effect |
| --- | --- | --- |
| Automated science, software, migration and offline export | **PASS** | Closed |
| Scenario 2 ambiguity | **RESOLVED** | Closed: 2A is verification PASS / physical feasibility FAIL; 2B is PASS / PASS |
| Physical GUI/display/GPU validation | **PENDING USER EXECUTION** | **BLOCKING** — execute [Doc 39](39_physical_gui_validation.md) |
| Native STK 13 import/playback | **PENDING USER EXECUTION** | **BLOCKING** — execute [Doc 40](40_stk13_native_validation.md) |

## Final-validation decision (2026-09-19)

**Release status: ❌ NOT READY.** Scenario 2 is no longer a release blocker. The
original acceptance text explicitly expected the 0.050 N·m wheels to be feasible,
but that expectation conflicts with the unchanged validated dynamics. Its formal
disposition is now:

- **Scenario 2A (0.050 N·m)**: software verification **PASS**, mission feasibility
  **FAIL**. The completed solve correctly reports RW-2 torque limitation,
  approximately 0.083901 N·m peak wheel torque, 167.803% usage and combined FAIL.
- **Scenario 2B (0.300 N·m control)**: software verification **PASS**, mission
  feasibility **PASS**, with unchanged geometry and approximately 27.967% usage.

Only two external evidence gates remain: the physical GUI/display/GPU checklist
and native STK 13 import/playback. Automated regression is **428 passed, 2 skipped**
on Python 3.9.4 and 3.12.10. No merge, tag or release is authorized by this
checklist.
