# 26 — Full Traceability Matrix

**Document ID**: DES-V4-26
**Status**: Phase 8 implementation and acceptance review
**Branch**: feature/v4-mission-geometry
**Baseline**: Phase 8 implementation candidate — 428 passed, 2 skipped

This document provides a FULL REQUIREMENT TRACEABILITY MATRIX for STK Attitude Designer v4.

## Status Definitions
- **IMPLEMENTED**: Code exists in the repository at baseline commit.
- **TESTED**: Dedicated unit/integration tests exist and pass.
- **PARTIAL**: Partially implemented or tested.
- **DESIGNED**: Specifications exist in documentation, but code is not yet written.
- **DEFERRED**: Requirement acknowledged but explicitly postponed to a future version.
- **MISSING**: Requirement lacks both design and implementation.

---

## Domain: Orbit Propagation

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-ORB-01 | SGP4 propagation (sgp4>=2.20, WGS72) | - | `orbit/sgp4_propagator.py` | `test_orbit_propagation.py` (17 tests) | IMPLEMENTED, TESTED | Vallado AIAA-2006-6753 benchmark verified. |
| REQ-ORB-02 | Keplerian propagation (Newton-Raphson, tol=1e-13) | - | `orbit/keplerian_propagator.py` | `test_orbit_propagation.py` | IMPLEMENTED, TESTED | - |
| REQ-ORB-03 | TEME→ECEF transformation (IAU-82 GMST) | - | `geometry/frames.py` | `test_reference_frames.py` (13 tests) | IMPLEMENTED, TESTED | - |
| REQ-ORB-04 | Orbit presets (SSO 561km, ISS, etc.) | Doc 04, Wiki ch.27 | `ui/orbit_panel.py` | `tests/gui/test_phase7_panels.py` | IMPLEMENTED, TESTED | Six UI presets populate canonical orbit definitions. |

## Domain: WGS84 & Earth Geometry

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-GEO-01 | WGS84 constants (NGA STND.0036) | - | `geometry/wgs84.py` | `test_wgs84_geometry.py` (14 tests) | IMPLEMENTED, TESTED | - |
| REQ-GEO-02 | Ray-ellipsoid intersection | - | `geometry/wgs84.py` | `test_wgs84_geometry.py` | IMPLEMENTED, TESTED | - |
| REQ-GEO-03 | Bowring geodetic inversion | - | `geometry/wgs84.py` | `test_wgs84_geometry.py` | IMPLEMENTED, TESTED | 10k-point grid verified. |
| REQ-GEO-04 | Surface normal computation | - | `geometry/wgs84.py` | `test_wgs84_geometry.py` | IMPLEMENTED, TESTED | - |
| REQ-GEO-05 | SSP projection | - | `geometry/wgs84.py` | `test_wgs84_geometry.py` | IMPLEMENTED, TESTED | - |

## Domain: Reference Frames

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-FRM-01 | TEME frame | - | `geometry/frames.py` | `test_reference_frames.py` | IMPLEMENTED, TESTED | - |
| REQ-FRM-02 | ECEF frame | - | `geometry/frames.py` | `test_reference_frames.py` | IMPLEMENTED, TESTED | - |
| REQ-FRM-03 | VVLH frame construction | - | `geometry/frames.py` | `test_reference_frames.py` | IMPLEMENTED, TESTED | - |
| REQ-FRM-04 | Body frame | - | `geometry/frames.py` | `test_reference_frames.py` | IMPLEMENTED, TESTED | Identity = VVLH convention. |
| REQ-FRM-05 | Sensor frame | - | `domain/sensor.py` | `test_reference_frames.py` | IMPLEMENTED, TESTED | - |
| REQ-FRM-06 | GMST computation (IAU-82) | - | `geometry/frames.py` | `test_reference_frames.py` | IMPLEMENTED, TESTED | - |

## Domain: Sensor Model

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-SEN-01 | Rectangular FOV (4 corner rays) | - | `domain/sensor.py`, `geometry/sensor_footprint.py` | `test_sensor_footprint.py` (21 tests) | IMPLEMENTED, TESTED | - |
| REQ-SEN-02 | Conical FOV (N boundary rays) | - | `domain/sensor.py`, `geometry/sensor_footprint.py` | `test_sensor_footprint.py` | IMPLEMENTED, TESTED | - |
| REQ-SEN-03 | Mounting rotation (Euler 321) | - | `domain/sensor.py` | `test_sensor_footprint.py` | IMPLEMENTED, TESTED | - |
| REQ-SEN-04 | Mounting translation offset | - | `domain/sensor.py` | `test_sensor_footprint.py` | IMPLEMENTED, TESTED | - |
| REQ-SEN-05 | Footprint projection onto WGS84 | - | `geometry/sensor_footprint.py` | `test_sensor_footprint.py` | IMPLEMENTED, TESTED | - |
| REQ-SEN-06 | Swath width / along-track length | - | `geometry/sensor_footprint.py` | `test_sensor_footprint.py` | IMPLEMENTED, TESTED | - |
| REQ-SEN-07 | Ground motion velocity | - | `geometry/sensor_footprint.py` | `test_sensor_footprint.py` | IMPLEMENTED, TESTED | - |
| REQ-SEN-08 | Sensor presets | Doc 07 | - | - | DESIGNED | Not implemented yet. |
| REQ-SEN-09 | Footprint trail / accumulation | Doc 11/22 | `ui/map_2d_widget.py` | `tests/gui/test_phase7_presentation_and_map.py` | IMPLEMENTED, TESTED | Three bounded trail modes; no unbounded playback history. |

## Domain: FMC (Forward Motion Compensation)

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-FMC-01 | FMC Off mode | - | `pointing/fmc_law.py` | `test_fmc_solver.py` (21 tests) | IMPLEMENTED, TESTED | - |
| REQ-FMC-02 | FMC Slowdown mode | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-FMC-03 | FMC Ground Lock | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-FMC-04 | Quintic C2 ramp transitions | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-FMC-05 | SO(3) attitude composition | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-FMC-06 | Along-track only scaling | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | P4-02 correction applied. |
| REQ-FMC-07 | Ground Lock conflict with roll scan | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | `GROUND_LOCK_SUPPRESSES_FOOTPRINT_SCAN` warning. |
| REQ-FMC-08 | FMC off-nadir pitch limit | - | `pointing/fmc_law.py` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-FMC-09 | Target tracking (lat/lon) | - | - | - | DEFERRED | Postponed to v4.2+. |

## Domain: Body Kinematics

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-KIN-01 | Body-to-TEME rotation chain | - | `pointing/` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-KIN-02 | SO(3) Lie algebra rate extraction | - | `pointing/` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-KIN-03 | Body angular velocity | - | `pointing/` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | - |
| REQ-KIN-04 | Body angular acceleration | - | `pointing/` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | Central differences. |
| REQ-KIN-05 | Includes orbital transport rate | - | `pointing/` | `test_fmc_solver.py` | IMPLEMENTED, TESTED | P4-04 correction applied. |

## Domain: ADCS & Reaction Wheels

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-ADC-01 | Rigid-body inverse dynamics (Euler) | - | `adcs/` | `test_adcs_feasibility.py` (19 tests) | IMPLEMENTED, TESTED | - |
| REQ-ADC-02 | No gyroscopic wheel feedback | P5-01 | `adcs/` | - | DELIBERATE OMISSION | Preliminary model, per P5-01. |
| REQ-ADC-03 | 4 RW presets (ortho, pyr, tet, custom) | - | `adcs/wheel_config.py`, `adcs/config.py` | `test_wheel_presets.py` (8 tests) | IMPLEMENTED, TESTED | - |
| REQ-ADC-04 | Pyramid cant angle from +Z | P5-03 | `adcs/wheel_config.py` | `test_wheel_presets.py` | IMPLEMENTED, TESTED | Default arccos(1/√3) ≈ 54.736°. |
| REQ-ADC-05 | Weighted pseudo-inverse allocation | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-06 | LP pure-axis authority | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-07 | Controllability rank check | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-08 | Momentum integration (trapezoidal) | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-09 | RPM computation | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-10 | Actuator margin metrics | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-11 | s_max search (grid + bisection) | - | `adcs/optimizer.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-12 | Non-monotonicity handling | P5-05 | `adcs/optimizer.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | Grid fallback when non-monotonic. |
| REQ-ADC-13 | RW initial state / bias | - | `adcs/allocation.py` | `test_adcs_feasibility.py` | IMPLEMENTED, TESTED | - |
| REQ-ADC-14 | Bounded null-space optimization | - | - | - | DELIBERATE OMISSION | Deliberate simplification. |
| REQ-ADC-15 | Wheel gyroscopic coupling in dynamics | P5-01 | - | - | DELIBERATE OMISSION | Per P5-01. |

## Domain: MissionSolution & Pipeline

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-MSN-01 | MissionSolution dataclass | - | `domain/mission.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-02 | SO(3) orthogonality check | - | `domain/mission.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-03 | Quaternion normalization check | - | `domain/mission.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-04 | solve_mission() entry point | - | `pipeline/mission_pipeline.py` | `test_mission_pipeline.py` (12 tests) | IMPLEMENTED, TESTED | - |
| REQ-MSN-05 | Feed-forward pipeline stages | - | `pipeline/mission_pipeline.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-06 | SHA-256 configuration digest | - | `domain/mission.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-07 | Structured error results | - | `pipeline/mission_pipeline.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-08 | MissionSolution.belongs_to() check | - | `domain/mission.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |
| REQ-MSN-09 | Zero Qt dependencies in pipeline | - | `pipeline/mission_pipeline.py` | `test_mission_pipeline.py` | IMPLEMENTED, TESTED | - |

## Domain: Project Migration

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-MIG-01 | v1→v4 migration | - | `domain/project_migration.py` | `test_project_migration_v4.py` (5 tests) | IMPLEMENTED, TESTED | - |
| REQ-MIG-02 | v2→v4 migration | - | `domain/project_migration.py` | `test_project_migration_v4.py` | IMPLEMENTED, TESTED | - |
| REQ-MIG-03 | v3→v4 migration | - | `domain/project_migration.py` | `test_project_migration_v4.py` | IMPLEMENTED, TESTED | - |
| REQ-MIG-04 | legacy enabled default=False | P6-02 | `domain/project_migration.py` | `test_project_migration_v4.py` | IMPLEMENTED, TESTED | - |
| REQ-MIG-05 | Schema version 4.0.0 | - | `domain/project_migration.py` | `test_project_migration_v4.py` | IMPLEMENTED, TESTED | - |
| REQ-MIG-06 | v4 project roundtrip | - | `domain/project_migration.py` | `test_project_migration_v4.py` | IMPLEMENTED, TESTED | - |
| REQ-MIG-07 | External Custom CSV metadata warning | Doc 34 | `exporters/project_serializer.py` | `test_external_csv_integrity.py` | IMPLEMENTED, TESTED | v4.0 uses mtime/size, not content hashing. |

## Domain: State Machine

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-STM-01 | SolutionState enum | - | `ui/solution_state.py` | - | IMPLEMENTED, TESTED | - |
| REQ-STM-02 | Stale worker rejection | - | `ui/main_window.py` | - | IMPLEMENTED, TESTED | - |
| REQ-STM-03 | Debounce timer (180ms) | - | `ui/main_window.py` | - | IMPLEMENTED | - |
| REQ-STM-04 | Status badge UI | - | `ui/main_window.py` | - | IMPLEMENTED | - |
| REQ-STM-05 | Export gating (disabled on error) | - | `ui/main_window.py` | - | IMPLEMENTED, TESTED | - |

## Domain: UI/GUI — Phase 7

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-GUI-01 | OrbitPanel | Doc 21 | `ui/orbit_panel.py` | `tests/gui/test_phase7_panels.py` | IMPLEMENTED, TESTED | TLE and Keplerian modes plus presets. |
| REQ-GUI-02 | SensorPanel | Doc 21 | `ui/sensor_panel.py` | `tests/gui/test_phase7_panels.py` | IMPLEMENTED, TESTED | Rectangular/conical and mounting pose. |
| REQ-GUI-03 | FMCPanel | Doc 21 | `ui/fmc_panel.py` | `tests/gui/test_phase7_panels.py` | IMPLEMENTED, TESTED | Explicit requested value vs s_max Apply. |
| REQ-GUI-04 | MissionPresentationModel | Doc 21 | `ui/mission_presentation.py` | `tests/gui/test_phase7_presentation_and_map.py` | IMPLEMENTED, TESTED | Formatting only; no science. |
| REQ-GUI-05 | Timeline FMC overlay track | Doc 21 | `ui/timeline_widget.py` | `tests/gui/test_phase7_timeline_and_help.py` | IMPLEMENTED, TESTED | Independent lane with ramp hatching. |
| REQ-GUI-06 | MainWindow v4 wiring | - | `ui/main_window.py` | `tests/gui/test_phase7_main_window.py` | IMPLEMENTED, TESTED | `solve_mission` plus stale `belongs_to` rejection. |
| REQ-GUI-07 | Basic vs Advanced mode layout | Doc 12/21 | `ui/main_window.py`, `ui/project_summary.py` | `tests/gui/test_responsive_layout_gui.py` | IMPLEMENTED, TESTED | Shared model; four-domain Advanced dock. |

## Domain: 2D Ground View

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-2DG-01 | GroundTrackMapWidget | Doc 22 | `ui/map_2d_widget.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Native Matplotlib canvas. |
| REQ-2DG-02 | Offline coastlines (.npz) | - | `resources/basemap/coastlines_110m.npz` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Natural Earth 1:110m, packaged offline. |
| REQ-2DG-03 | Antimeridian splitting | Doc 22 | `ui/map_2d_widget.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Lines interpolate; polygons clip. |
| REQ-2DG-04 | Footprint polygon display | - | `ui/map_2d_widget.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | MissionSolution footprint arrays only. |
| REQ-2DG-05 | Swath corridor trail | - | `ui/map_2d_widget.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Active-window, past-30s, full-pass modes. |

## Domain: 3D Mission View

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-3DV-01 | WGS84 Earth globe | Doc 23 | `viewer/viewer3d.py` | `tests/gui/test_view_3d_gui.py` | IMPLEMENTED, TESTED | Oblate a/b axes, grid and coastline drape. |
| REQ-3DV-02 | 3D orbit polyline | - | `viewer/viewer3d.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Published ECEF samples. |
| REQ-3DV-03 | Dynamic optical frustum | - | `viewer/viewer3d.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | In-place PolyData update; amber misses. |
| REQ-3DV-04 | 6 camera presets | - | `viewer/viewer3d.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | View-only operations. |
| REQ-3DV-05 | Layer toggles | - | `viewer/viewer3d.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Visibility only. |
| REQ-3DV-06 | Mission viewer upgrade | - | `viewer/viewer3d.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Legacy `AttitudeViewer` name retained. |

## Domain: STK Export

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-EXP-01 | STK 13 .a file writer | - | `stk/attitude_writer.py` | `test_io_export.py` (5 tests) | IMPLEMENTED, TESTED | - |
| REQ-EXP-02 | Quaternion scalar-last convention | - | `stk/attitude_writer.py` | `test_io_export.py` | IMPLEMENTED, TESTED | - |
| REQ-EXP-03 | Lagrange interpolation | - | `stk/attitude_writer.py` | `test_io_export.py` | IMPLEMENTED | - |
| REQ-EXP-04 | Dual-mode pre-export dialog | Doc 33 | `ui/export_dialog.py` | `test_stk_export_v4.py` | IMPLEMENTED, TESTED | Programmed remains default. |
| REQ-EXP-05 | Quaternion norm check (atol=1e-8 writer) | - | `stk/attitude_writer.py` | `test_io_export.py`, `test_stk_export_v4.py` | IMPLEMENTED, TESTED | - |
| REQ-EXP-06 | Legacy programmed attitude compatibility | Doc 33 | `stk/attitude_writer.py` | `test_stk_export_v4.py` | IMPLEMENTED, TESTED | Output path and convention preserved. |
| REQ-EXP-07 | v4 final attitude export | Doc 33 | `stk/attitude_writer.py`, `ui/main_window.py` | `test_stk_export_v4.py`, acceptance Scenario 4 | IMPLEMENTED, TESTED | VVLH only by approved v4.0 scope. |
| REQ-EXP-08 | Double-FMC warning and FMC badge | Doc 33 | `ui/export_dialog.py` | `test_stk_export_v4.py` | IMPLEMENTED, TESTED | Prevents ambiguous downstream composition. |

## Domain: Offline Operation

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-OFF-01 | No network calls in science | - | - | - | IMPLEMENTED, TESTED | - |
| REQ-OFF-02 | No external tile servers | - | `ui/map_2d_widget.py` | Phase 7 GUI tests | IMPLEMENTED, TESTED | Packaged Natural Earth vectors. |
| REQ-OFF-03 | Offline help catalog | - | - | - | IMPLEMENTED, TESTED | - |
| REQ-OFF-04 | Bundled spacecraft model | - | - | - | IMPLEMENTED | - |

## Domain: Python Compatibility

| Req ID | Requirement | Design Doc | Module(s) | Test(s) | Status | Remaining Gap |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-PYC-01 | Python 3.9.4 compatibility | - | - | CI | IMPLEMENTED, TESTED | 428 passed, 2 skipped. |
| REQ-PYC-02 | Python 3.12.10 compatibility | - | - | CI | IMPLEMENTED, TESTED | 428 passed, 2 skipped. |
| REQ-PYC-03 | `from __future__ import annotations` | - | - | - | IMPLEMENTED | Applied across v4 modules. |

---

## Summary Statistics

| Status | Count |
| --- | --- |
| **IMPLEMENTED** (No Tests) | 4 |
| **IMPLEMENTED, TESTED** | 73 |
| **DESIGNED** | 2 |
| **DEFERRED** | 1 |
| **DELIBERATE OMISSION** | 3 |
| **TOTAL REQUIREMENTS** | 83 |

*Updated at 2026-09-19*
