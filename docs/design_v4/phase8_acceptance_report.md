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
| 2A — Roll ±6° + FMC 70%, 0.050 N·m wheels | **PASS verification / FAIL mission feasibility** | Geometry, final attitude and ADCS calculation pass; the completed solve correctly reports RW-2 torque limitation, 0.083901 N·m peak wheel torque, 167.803% usage and combined FAIL. |
| 2B — Same maneuver, 0.300 N·m wheels | **PASS verification / PASS mission feasibility** | Geometry is unchanged; Geometry/ADCS/FMC pass at 27.967% torque usage. |
| 3 — Ground Lock | PASS | Drift below 0.10 m, speed below 0.010 m/s, median pitch rate within specified range. |
| 4 — STK export | PASS offline | Programmed and Final files pass STK 13 header/parser, uniform monotonic time and quaternion norm checks. Native STK import not executed. |
| 5 — Regression/migration | PASS | v1/v2/v3 migration checks and complete regression suites pass. |

### Original Scenario 2 ambiguity and formal disposition

The original acceptance table explicitly required the 0.050 N·m wheel set to be
`FEASIBLE`, so its original intent was that the maneuver execute successfully.
That expectation is physically inconsistent with the approved model: the
specified sinusoidal roll has peak acceleration
$6(2\pi \times 0.1)^2 = 2.369\ \mathrm{deg/s^2}$; with
$I_{xx}=4\ \mathrm{kg\,m^2}$, roll alone requires approximately
$0.165\ \mathrm{N\,m}$ body torque.

The discrepancy is not silently reinterpreted and the scientific model is not
tuned to produce a green result. The retained original rows are marked
`SUPERSEDED` in Doc 18. The approved acceptance meaning is now two-dimensional:

- **Verification result** asks whether the application computes and classifies
  the requested configuration correctly.
- **Mission feasibility** asks whether the configured spacecraft can execute the
  maneuver.

Scenario 2A therefore passes software verification precisely because it reports
the physical failure deterministically. Scenario 2B is the secondary feasible
control showing that changing actuator capability alone changes feasibility while
leaving the mission geometry unchanged.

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

Keep the branch unmerged and unreleased. The Scenario 2 ambiguity is resolved and
automated acceptance is complete. Execute the physical display/GPU checklist in
[Doc 39](39_physical_gui_validation.md) and native STK 13 checklist in
[Doc 40](40_stk13_native_validation.md), archive real evidence, and then reassess
Doc 36. Neither gate may be inferred from headless or offline-parser results.
