# Phase 8 Acceptance Report

**Branch**: `feature/v4-mission-geometry`
**Phase 7 prerequisite**: `db2a35c`
**Date**: 2026-09-19
**Decision**: **NOT READY FOR MERGE OR RELEASE**

## Implementation result

- Added a backward-compatible Programmed Attitude export and an explicit Final
  Attitude (FMC-corrected) export for VVLH.
- Added selected-profile quaternion/time validation, FMC status and a double-FMC
  warning to the pre-export dialog.
- Added the v4.0 Custom CSV mtime/size integrity baseline and load-time STALE
  behavior for changed or missing inputs.
- Added 20 Phase 8 unit, GUI and acceptance tests.

## Acceptance scenarios

| Scenario | Automated result | Evidence |
| --- | --- | --- |
| 1 — 561 km nadir baseline | PASS | 14.69 km swath, 4.90 km length, 7.043 km/s ground speed, torque below 1 µN m. |
| 2 — Roll ±6° + FMC 70% | **FAIL actuator gate** | FMC speed and attitude metrics pass; 0.083901 Nm peak wheel torque exceeds the 0.050 Nm wheel limit (167.803% usage). |
| 3 — Ground Lock | PASS | Drift below 0.10 m, speed below 0.010 m/s, median pitch rate within specified range. |
| 4 — STK export | PASS offline | Programmed and Final files pass STK 13 header/parser, uniform monotonic time and quaternion norm checks. Native STK import not executed. |
| 5 — Regression/migration | PASS | v1/v2/v3 migration checks and complete regression suites pass. |

Scenario 2 is not a software regression. The specified sinusoidal roll has peak
acceleration (6(2\pi 0.1)^2 = 2.369\ \mathrm{deg/s^2}); with
(I_{xx}=4\ \mathrm{kg\,m^2}), roll alone requires approximately
(0.165\ \mathrm{N\,m}) body torque. The acceptance requirement must change the
scan dynamics, inertia/wheel hardware, or expected FAIL status before release.

## Automated validation

| Gate | Python 3.9.4 | Python 3.12.10 |
| --- | --- | --- |
| Full pytest | 428 passed, 2 skipped | 428 passed, 2 skipped |
| Ruff | PASS | Pinned gate executed under 3.9.4 |
| compileall | PASS | PASS |
| MkDocs strict | PASS | PASS |

The two skips are explicit environment dependencies:

1. PyVista performance/backend test unavailable in the headless environment.
2. Optional STK Python API unavailable because STK 13 is not installed.

## Manual and environmental evidence

The physical-display Phase 7 workflows, measured GPU playback budgets, ten-minute
resource test and native STK 13 import/playback were not executed. Headless tests
cover their data/state contracts, but this report does not convert those checks
into fabricated manual passes.

## Required disposition

Keep the branch unmerged and unreleased. Systems/requirements owners must first
resolve the Scenario 2 hardware/dynamics contradiction. Then execute the mandatory
physical-display workflows and native STK import on the resulting candidate,
rerun both full Python suites, and reassess Doc 36.
