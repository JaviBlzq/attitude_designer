# 32 — Phase 8 Scope Definition
**Document ID**: DES-V4-32
**Status**: Implemented; acceptance gate remains NOT READY
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

## Context

Phase 8 is defined in Doc 19 (DES-V4-19) as:
> "Phase 8: Full Acceptance Verification & Documentation"

The original spec defines Phase 8 deliverables as:
1. Execute full regression suite: `pytest tests/` (184 original + new tests)
2. Execute 5 Acceptance Scenarios from Doc 18
3. Update user wiki in `docs/wiki/`

However, the STK export upgrade (exporting FMC-corrected final attitude) was also mentioned in the implementation progress as Phase 8 work. This document clarifies the full Phase 8 scope.

## Goals

1. **STK Export v4 Upgrade**: Modify the STK .a file exporter to support exporting the FMC-corrected final attitude (from MissionAttitudeSolution) in addition to the legacy programmed attitude.
2. **Full Acceptance Test Execution**: Execute all 5 acceptance scenarios from Doc 18 with quantitative verification.
3. **Wiki Documentation Update**: Update wiki chapters to reflect v4 implementation reality.
4. **End-to-End Validation**: Verify full pipeline from GUI parameter entry through visualization to file export.

## In Scope

### STK Export Modifications
- Add option in export dialog to choose: Programmed Attitude vs Final (FMC) Attitude
- When mission geometry is disabled, only programmed attitude is available (grayed out)
- When mission geometry is enabled, user can choose which to export
- Update stk/attitude_writer.py to accept MissionAttitudeSolution quaternions
- Add pre-export validation for FMC quaternions (unit norm, monotonic time)
- Update export dialog to show FMC status badge
- Add acceptance test for FMC attitude STK export (Scenario 4 variant)

### Acceptance Verification
- Scenario 1: Nominal Mission Baseline (SSO Nadir Hold)
- Scenario 2: Roll Pendulum + FMC Slowdown 70% (Flagship)
- Scenario 3: FMC Ground Lock (s=1.0)
- Scenario 4: STK 13 File Syntax & Export Integrity (both programmed and final)
- Scenario 5: Regression & Backward Compatibility

### Wiki Updates
- Update test counts (184 → current)
- Update project schema docs (v3.0 → v4.0.0)
- Add status badges to chapters 32 and 33 (if still unimplemented)
- Correct chapter 10 (disturbance torque ghost features)
- Document unified mission pipeline
- Cross-reference s_max in optimization chapter
- Update architecture chapter with v4 packages
- Add v4 glossary terms (TEME, ECEF, VVLH, SGP4, TLE, WGS84)

## Out of Scope

- No new scientific computation modules
- No numerical propagator additions
- No terrain/DEM modeling
- No target tracking
- No new GUI widgets (that's Phase 7)
- No performance optimization
- No closed-loop control simulation
- No new maneuver types

## Dependencies

| Dependency | Required For | Status |
|:---|:---|:---|
| Phase 6 (pipeline) | All Phase 8 work | ✅ Complete (d11a3dc) |
| Phase 7 (GUI) | End-to-end GUI validation, export dialog upgrade | ✅ Complete (`db2a35c`) |
| MissionSolution data model | Export upgrade | ✅ Complete |
| solve_mission() API | Acceptance tests | ✅ Complete |

> [!WARNING]
> **Phase 7 is a hard prerequisite for full Phase 8 execution.** The STK export upgrade requires Phase 7's GUI wiring (CalculationTask calling solve_mission() instead of generate_solution()) to produce MissionAttitudeSolution objects that can be exported. Without Phase 7, only the programmed-attitude half of Phase 8 can be executed.

## Inputs

- MissionSolution with final_attitude (MissionAttitudeSolution)
- Existing stk/attitude_writer.py
- Existing ui/export_dialog.py
- Doc 18 acceptance test specifications
- Wiki chapters 01-33

## Outputs

- Updated stk/attitude_writer.py (or new v4 wrapper)
- Updated ui/export_dialog.py with FMC attitude option
- Acceptance test results log
- Updated wiki chapters
- Phase 8 completion report

## Acceptance Criteria

### STK Export
1. Export dialog offers "Programmed Attitude" and "Final Attitude (FMC)" radio buttons
2. When mission geometry is disabled, only programmed attitude is selectable
3. Exported FMC quaternions maintain ||q|| - 1| < 1e-6
4. Exported timestamps are monotonically increasing
5. STK 13 header format is correct
6. File loads in STK 13 without syntax errors

### Acceptance Scenarios
7. Scenario 1: All 7 metrics pass within specified tolerances
8. Scenario 2: All 8 metrics pass within specified tolerances
9. Scenario 3: All 3 metrics pass within specified tolerances
10. Scenario 4: Both programmed and FMC exports pass 4 validation rules
11. Scenario 5: All tests pass (current baseline + new), legacy projects migrate cleanly

### Wiki
12. mkdocs build --strict passes with 0 errors
13. Test count updated to actual current count
14. Project schema documentation updated
15. Ghost features qualified with status badges

## Risks

| Risk | Likelihood | Impact | Mitigation |
|:---|:---|:---|:---|
| Phase 7 not complete | High | Blocks GUI validation | Execute headless acceptance tests via solve_mission() API |
| STK quaternion convention mismatch | Low | Incorrect attitude in STK | Validate against known analytical case |
| Wiki update scope creep | Medium | Delays release | Limit to factual corrections only |
| FMC attitude interpolation artifacts | Low | STK rendering artifacts | Use same Lagrange order as programmed attitude |

## Tests

### Automated
- `test_stk_export_fmc_attitude.py`: FMC quaternion export, unit norm, monotonic time
- `test_stk_export_programmed_vs_final.py`: Both paths produce valid .a files
- `test_acceptance_scenario_1.py` through `test_acceptance_scenario_5.py`
- Full regression: `pytest tests/ -q` → 100% pass rate

### Manual
- Load exported .a file in STK 13 (if available)
- Visual inspection of attitude playback in STK
- Wiki navigation check in localhost mkdocs server

## Manual Workflows

1. Open sample project with FMC enabled
2. Configure SSO 561km + Roll scan + FMC 70%
3. Verify pipeline solves successfully (green badge)
4. Open export dialog
5. Select "Final Attitude (FMC)"
6. Export to .a file
7. Verify file structure and quaternion norms
8. If STK available: import and verify attitude playback

## Commit Instructions

- Branch: feature/v4-mission-geometry
- Commit message: `feat(v4): add Phase 8 STK export v4 and acceptance verification`
- Do NOT merge to main
- Do NOT create release tags

## Implementation outcome (2026-09-19)

The dual-mode export, v4.0 CSV metadata warning and automated acceptance suite are
implemented. Scenarios 1, 3, 4 and 5 pass their automated criteria. Scenario 2
correctly reports actuator saturation for the specified 50 mN m wheels, so the
release gate remains NOT READY pending requirements disposition and manual/native
STK evidence.
