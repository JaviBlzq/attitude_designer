# 37 — Phase 8 Codex Implementation Prompt
**Document ID**: DES-V4-37
**Status**: Pre-Phase 8 Systems Review
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

> [!IMPORTANT]
> This prompt is SELF-CONTAINED for Codex execution. Do NOT execute it now. It requires Phase 7 to be implemented first.

---

## CODEX IMPLEMENTATION PROMPT: Phase 8 — STK Export v4 & Full Acceptance Verification

### Context

You are implementing Phase 8 of STK Attitude Designer v4.

**Branch**: `feature/v4-mission-geometry`
**Prerequisite**: Phase 7 MUST be fully implemented and merged before starting Phase 8.
**Expected baseline after Phase 7**: All Phase 7 tests passing (390 original + ~17 new GUI tests).

### Phase 8 Scope

Phase 8 has TWO components:

**Component A: STK Export v4 Upgrade**
- Modify the STK .a file export to support exporting FMC-corrected final attitude
- Add export mode selection to export dialog (Programmed vs Final)
- Validate FMC quaternions before export

**Component B: Full Acceptance Verification**
- Execute all 5 acceptance scenarios from Doc 18
- Verify quantitative results within specified tolerances
- Update wiki documentation

### Component A: STK Export Modifications

#### Files to Modify

1. **`src/stk_attitude_designer/stk/attitude_writer.py`**:
   - Add function `write_mission_attitude_file()` that accepts `MissionSolution` instead of `AttitudeSolution`
   - Extract quaternions from `solution.final_attitude.quaternion_xyzw`
   - Convert to STK scalar-last convention (reference-to-body)
   - Maintain same header format, Lagrange interpolation, normalization check
   - When `solution.final_attitude` is None (geometry disabled), raise ValueError with message

2. **`src/stk_attitude_designer/ui/export_dialog.py`** (PreExportDialog):
   - Add radio button group:
     - "Programmed Attitude (legacy)" — default, always available
     - "Final Attitude (FMC-corrected)" — only enabled when MissionSolution has final_attitude
   - When Final selected, run quaternion validation on MissionSolution quaternions instead of AttitudeSolution
   - Add warning label: "Note: Final attitude includes FMC pointing correction. Do not apply additional FMC in STK."
   - Add FMC status badge (PASS/WARNING/FAIL) from MissionSolution

3. **`src/stk_attitude_designer/ui/main_window.py`**:
   - Update export action to pass both AttitudeSolution AND MissionSolution to export dialog
   - Only pass MissionSolution when mission_geometry.enabled and solution.final_attitude is not None

#### Files to Create

4. **`tests/unit/test_stk_export_v4.py`**:
   - `test_export_programmed_attitude_unchanged`: Export programmed attitude, verify identical to v3 behavior
   - `test_export_final_attitude_fmc_slowdown`: Export FMC 70% final attitude, verify pitch-back present
   - `test_export_final_attitude_ground_lock`: Export Ground Lock final attitude, verify tracking present
   - `test_export_final_quaternion_normalization`: All quaternions within ||q||-1| < 1e-6
   - `test_export_final_monotonic_timestamps`: Timestamps strictly increasing
   - `test_export_final_unavailable_when_geometry_disabled`: ValueError raised
   - `test_export_dialog_radio_buttons`: GUI test for radio button behavior

#### Key Implementation Warnings

- **DO NOT** change the quaternion convention. STK expects reference-to-body, scalar-last.
- **DO NOT** modify the MissionSolution or MissionAttitudeSolution dataclasses.
- **DO NOT** change any science computation modules.
- The MissionAttitudeSolution quaternions are in body frame. You need to convert them to STK's expected convention:
  - MissionAttitudeSolution stores body-to-VVLH rotation matrices and scalar-last quaternions
  - STK expects reference-to-body quaternions — for VVLH reference frame, the body-to-VVLH quaternion IS the reference-to-body quaternion
  - For J2000 reference frame, compose: R_body_to_J2000 = R_ECEF_to_TEME @ R_VVLH_to_ECEF @ R_body_to_VVLH

### Component B: Acceptance Verification

#### Files to Create

5. **`tests/acceptance/test_scenario_1_nominal.py`**:
   - SSO 561 km, nadir hold, FMC OFF
   - Verify: swath 14.69±0.10 km, footprint 4.90±0.05 km, speed 7.02±0.05 km/s, torque < 1e-6 Nm

6. **`tests/acceptance/test_scenario_2_fmc_slowdown.py`**:
   - SSO 561 km, Roll ±6° 0.1 Hz, FMC s=0.70, window [15,45]s, ramp 3s
   - Verify: speed 2080-2130 m/s, roll preserved 5.95-6.05°, pitch rate -0.560 to -0.525°/s, peak torque 25-35 mNm, margin ≥25%

7. **`tests/acceptance/test_scenario_3_ground_lock.py`**:
   - SSO 561 km, Ground Lock s=1.0, window [10,30]s, ramp 2.5s
   - Verify: drift < 0.10 m, ground velocity < 0.010 m/s, pitch rate -0.790 to -0.755°/s

8. **`tests/acceptance/test_scenario_4_stk_export.py`**:
   - Export Scenario 2 profile as .a file
   - Verify: STK 13 header, monotonic timestamps, quaternion norms < 1e-6
   - Export BOTH programmed and final attitude variants

9. **`tests/acceptance/test_scenario_5_regression.py`**:
   - Run full test suite (pytest tests/ -q)
   - Verify: all tests pass, zero regressions
   - Load sample v1, v2, v3 project files, verify migration

### Wiki Updates

10. **`docs/wiki/01_getting_started.md`**: Update test count to current value
11. **`docs/wiki/10_adcs_analysis.md`**: Add status badges qualifying gravity gradient and magnetic torque as planned future features
12. **`docs/wiki/19_project_files.md`**: Update schema to v4.0.0 format
13. **`docs/wiki/24_testing.md`**: Update test count and add v4 test suites
14. **`docs/wiki/25_glossary.md`**: Add TEME, ECEF, VVLH, SGP4, TLE, WGS84
15. **`docs/wiki/32_2d_ground_view.md`**: Add [!IMPORTANT] status badge: Planned Feature (Phase 7)
16. **`docs/wiki/33_3d_mission_view.md`**: Add [!IMPORTANT] status badge: Planned Feature (Phase 7)

### Testing

After implementation, run:
```bash
pytest tests/ -p no:cacheprovider --basetemp=build/pytest_temp -q
```

Expected: All tests pass (current baseline + new acceptance tests + export tests).

Also run:
```bash
cd docs && mkdocs build --strict
```

Expected: 0 errors.

### Commit Instructions

- **Commit checkpoint after Component A**: `feat(v4): upgrade STK export for FMC final attitude`
- **Commit checkpoint after Component B**: `feat(v4): add acceptance verification and wiki updates`
- **Final commit**: `feat(v4): Phase 8 complete — STK export v4 and acceptance verification`
- **Branch**: `feature/v4-mission-geometry`
- **Do NOT merge** to main
- **Do NOT create** release tags
- **Do NOT push** without explicit approval

### Dependencies

- Phase 7 MUST be complete (CalculationTask calls solve_mission(), MissionSolution available in UI)
- All Phase 6 pipeline code (solve_mission, MissionSolution, MissionAttitudeSolution)
- Existing stk/attitude_writer.py as template

### If Phase 7 Is Not Complete

If Phase 7 is not yet implemented when this prompt is executed:
1. Skip Component A GUI modifications (export dialog radio buttons)
2. Implement write_mission_attitude_file() as a standalone function callable from tests
3. Execute acceptance scenarios using solve_mission() API directly (headless)
4. Mark GUI tests as `@pytest.mark.skip(reason="Requires Phase 7")`
5. Complete wiki updates regardless

Make the prompt thorough and self-contained.
