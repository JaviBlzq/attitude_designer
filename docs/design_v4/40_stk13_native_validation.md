# 40 — Native STK 13 Validation Checklist

**Status**: PENDING USER EXECUTION
**Purpose**: Validate Programmed and Final attitude files in an installed STK 13 instance.

## Test record and prerequisites

| Field | Record |
| --- | --- |
| Date / tester | |
| Git commit | |
| STK 13 exact version/build | |
| STK license/modules | |
| Exported Programmed file | |
| Exported Final file | |
| STK scenario/archive evidence | |

1. Configure Scenario **2B**: 561 km circular orbit, inclination 97.60°, RAAN
   120°, rectangular 1.5°×0.5° sensor, Roll ±6° at 0.1 Hz, FMC 70% from 15–45 s
   with 3 s ramps, and 0.300 N·m wheel limits. Recalculate to CURRENT.
2. Confirm the project reference frame is **VVLH** and record scenario epoch,
   start/end time, duration and sample interval.
3. Export once with **Programmed Attitude (legacy)** and once with **Final Attitude
   (FMC-corrected)**. Keep the two files clearly named.
4. In STK 13 create a scenario with the same epoch and analysis interval. Create
   two otherwise identical satellites with a trajectory matching the exported
   mission orbit. VVLH attitude depends on the importing object's trajectory, so
   a different trajectory is not a valid comparison.
5. Assign the Programmed file to one satellite and the Final file to the other as
   external attitude. Do not enable an STK FMC/target-pointing correction on
   either satellite during the base comparison.

## Native validation

| ID | Verification action | Expected Programmed Attitude | Expected Final Attitude | PASS / FAIL | Notes / evidence |
| --- | --- | --- | --- | --- | --- |
| A | Import each `.a` file through STK's external-attitude workflow. | Imports without syntax/header error. | Imports without syntax/header error. | | |
| B | Inspect scenario epoch and first timestamp. | First record is 0 s relative to the exported scenario epoch. | Same epoch and first time as Programmed. | | |
| C | Inspect final timestamp and point count/duration. | Start/end samples cover the complete 60 s mission at the exported cadence. | Same start, end, duration and point count. | | |
| D | Confirm the attitude coordinate axes/reference. | STK resolves `AWB VVLH` against the programmed satellite trajectory. | STK resolves the same VVLH axes; no J2000/Fixed assumption is introduced. | | |
| E | Check a known near-identity/nadir sample and inspect quaternion components if STK exposes them. | Scalar-last reference-to-body ordering produces the expected body orientation, not an inverse/mirrored attitude. | Same convention; before FMC activation it agrees with Programmed. | | |
| F | Play 0–60 s and compare with the application timeline. | Smooth ±6° programmed roll scan with the expected phase and direction. | Same programmed roll scan plus the FMC pitch correction. | | |
| G | Compare Roll sign at recorded positive and negative roll extrema. | Positive/negative extrema match the application's Roll sign. | Roll sign and extrema remain preserved under FMC. | | |
| H | Compare 0–15 s, settled 18–42 s and post-45 s intervals. | Contains no FMC pitch-back; only programmed attitude is present. | Matches Programmed before activation, shows pitch-back during FMC, and follows the documented exit transition afterward. | | |
| I | Inspect pitch motion through both 3 s ramps. | No FMC ramp. | Entry/exit are continuous with no attitude jump, quaternion flip or visible interpolation spike. | | |
| J | Inspect the exact first and last samples by stepping rather than free playback. | Both endpoint samples are accepted and oriented consistently. | Both endpoint samples are accepted and oriented consistently. | | |
| K | Verify STK object properties/pointing commands for the Final satellite. | No additional FMC is needed for this comparison. | **No STK FMC or additional pointing law is active**; observed correction appears exactly once. | | |
| L | Replay, pause and scrub both satellites at identical times. | Attitude remains repeatable and synchronized to STK scenario time. | Repeatable, synchronized, and distinct from Programmed only where FMC composition requires it. | | |

## Gate decision

| Decision | Selection / notes |
| --- | --- |
| Programmed mode PASS | ☐ |
| Final mode PASS | ☐ |
| No double FMC confirmed | ☐ |
| One or more FAIL / retest required | ☐ |
| Tester sign-off | |

Offline parser and quaternion tests do not satisfy this native gate. It remains
**PENDING** until an STK 13 operator completes the table and archives evidence.
