# 33 — STK Export v4 Review
**Document ID**: DES-V4-33
**Status**: Decision implemented in Phase 8
**Branch**: feature/v4-mission-geometry
**Baseline**: d11a3dc (Phase 6 complete) — 390 passed, 2 skipped

## Key Question

> Should STK export write the **programmed attitude** or the **final attitude including FMC correction**?

This document analyzes the design question, reviews current behavior, and provides a recommendation.

## 1. Current Behavior

The current STK export pipeline works as follows:

1. `ui/export_dialog.py` (PreExportDialog) receives `AttitudeSolution` — the **programmed** attitude.
2. It validates quaternion norms, monotonic timestamps, and kinematic limits.
3. `stk/attitude_writer.py` (write_attitude_file) writes an STK 13 `.a` file using `AttitudeTimeQuaternions` format.
4. Quaternion convention: reference-to-body, scalar-last (x, y, z, w). Enforced Lagrange interpolation.
5. Quaternion normalization guard: `atol=1e-8`.

**Critical finding**: The export has **zero awareness of FMC**. It receives `AttitudeSolution` (the v3 programmed profile), not `MissionAttitudeSolution` (the v4 FMC-corrected final attitude). Even when the user configures FMC slowdown or ground lock, the exported .a file contains only the raw programmed attitude angles (roll/pitch/yaw from the timeline engine), without any FMC pitch-back correction.

The export dialog at line 108 accesses `self.solution.quaternion_stk` — these are the programmed quaternions converted to STK convention, not the composed final attitude.

## 2. Desired v4 Behavior

In v4, there are TWO distinct attitude solutions:

### A. Programmed Attitude (`AttitudeSolution`)
- The attitude commanded by the timeline engine (hold, slew, scan sequences)
- Defined purely in VVLH (body-to-VVLH rotation)
- Independent of orbit, sensor, or FMC
- This is what v3 always exported

### B. Final Attitude (`MissionAttitudeSolution`)
- The composed attitude after FMC correction: R_final = R_prog @ D_body
- Includes orbital transport rates
- Defined as body-to-VVLH composed with FMC correction
- Contains body_to_vvlh, quaternion_xyzw, body_rate_rad_s, body_accel_rad_s2
- Only available when mission_geometry.enabled = True

### Recommendation: Support BOTH export modes

The export dialog should offer two radio buttons:

```
[●] Programmed Attitude (legacy v3 compatible)
    └─ Exports the raw timeline attitude without FMC correction
    └─ Always available
    └─ Compatible with external FMC controllers in STK

[○] Final Attitude (FMC-corrected)
    └─ Exports the composed attitude including FMC pointing
    └─ Only available when mission geometry is enabled
    └─ Includes FMC pitch-back for ground speed reduction
    └─ Useful for validating total satellite motion in STK
```

## 3. Compatibility Risk Analysis

| Scenario | Programmed Export | Final Export | Risk |
|:---|:---|:---|:---|
| Legacy v3 projects (FMC disabled) | ✅ Identical to v3 | ⚠️ Not available (grayed out) | None |
| v4 project, FMC OFF | ✅ Same as programmed | ✅ Identical to programmed | None |
| v4 project, FMC Slowdown | ✅ Roll/pitch/yaw only | ✅ Includes FMC pitch-back | Need clear labeling |
| v4 project, Ground Lock | ✅ Roll/pitch/yaw only | ✅ Includes Ground Lock tracking | Need clear labeling |
| User has external FMC in STK | ✅ Correct: export programmed, apply FMC in STK | ❌ Wrong: would double-apply FMC | **HIGH RISK** |
| User wants to validate total motion | ❌ Misleading: doesn't show actual satellite motion | ✅ Correct: shows real motion | None |

> [!WARNING]
> **Double-FMC Risk**: If a user exports the FMC-corrected final attitude and then applies an additional FMC controller within STK, the FMC correction would be applied twice. The export dialog MUST clearly label this risk.

## 4. Reference Frame Considerations

### Programmed Attitude
- Currently exported in the user-selected reference frame (J2000, ICRF, Fixed, VVLH/AWB)
- Body-to-VVLH rotation is converted to the selected frame using VVLH-to-frame transformation
- Works correctly for VVLH export (most common STK use case)

### Final Attitude
- MissionAttitudeSolution stores body-to-VVLH rotation matrices
- To export in J2000/ICRF, would need: R_body_to_J2000 = R_ECEF_to_J2000 @ R_VVLH_to_ECEF @ R_body_to_VVLH
- This requires orbit state at each time step (available in MissionSolution)
- For VVLH export, the body-to-VVLH matrix can be used directly

### Implementation Consideration
- VVLH export is simplest: body-to-VVLH is already computed
- J2000/ICRF export requires the full frame chain, which is available in the MissionSolution but not in the current export path
- Fixed (ECEF) export also requires orbit state

## 5. Acceptance Tests Needed

1. **Export programmed attitude with FMC OFF**: Output must be bitwise identical to v3 export.
2. **Export programmed attitude with FMC ON**: Output must be identical to FMC OFF (programmed attitude is independent of FMC).
3. **Export final attitude with FMC Slowdown 70%**: Quaternions must reflect the FMC pitch-back. Pitch angle should show ~-0.54°/s rate during settled window.
4. **Export final attitude with Ground Lock**: Quaternions must reflect ground-point tracking. Pitch angle should show ~-0.77°/s rate during dwell.
5. **Quaternion normalization**: Both export paths maintain ||q|| - 1| < 1e-6.
6. **Reference frame consistency**: VVLH export with FMC matches solve_mission() output.
7. **Disabled mission geometry**: Final attitude option is grayed out / unavailable.
8. **Double-FMC warning**: Export dialog shows clear warning when exporting final attitude.

## 6. Recommendation

| # | Recommendation | Priority |
|:---|:---|:---|
| R1 | Add radio button in export dialog: Programmed vs Final | P0 |
| R2 | Default to Programmed for backward compatibility | P0 |
| R3 | Gray out Final when mission_geometry.enabled=False | P0 |
| R4 | Add prominent warning about double-FMC risk | P1 |
| R5 | Start with VVLH-only export for final attitude | P1 |
| R6 | Add J2000/ICRF final attitude export in v4.1 | P2 |
| R7 | Add .e ephemeris export alongside .a attitude | P3 |
| R8 | Document in wiki chapter 18 the two export modes | P1 |

## 7. Legacy vs v4 Export Distinction

### Legacy Export (v3 and earlier)
- Single export path: programmed attitude
- No orbit awareness
- No FMC awareness
- Simple and reliable

### v4 Mission Attitude Export (Phase 8)
- Dual export paths: programmed OR final
- Orbit-aware (for frame transformations)
- FMC-aware (for composed attitude)
- More complex but more useful

The transition should be transparent: existing users see the same behavior by default, new users get additional capability.

## 8. Implementation outcome (2026-09-19)

Recommendations R1-R5 and R8 are implemented. Final-attitude export is deliberately
VVLH-only in v4.0; J2000/ICRF/Fixed final-frame composition remains deferred under
R6. Automated tests verify that FMC OFF final export equals programmed export,
while Slowdown and Ground Lock produce distinct normalized, monotonic histories.
