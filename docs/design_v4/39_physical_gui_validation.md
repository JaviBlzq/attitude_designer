# 39 — Physical GUI Validation Checklist

**Status**: PENDING USER EXECUTION
**Purpose**: Final validation on a real display and GPU; headless tests do not satisfy this gate.

## Test record

| Field | Record |
| --- | --- |
| Date / tester | |
| Git commit | |
| OS and display scaling | |
| GPU and driver | |
| Primary resolution | |
| Secondary resolution, if available | |
| Python environment | |
| Evidence location (screenshots/logs) | |

Use a clean checkout of `feature/v4-mission-geometry`. Launch from the repository
root with `stk-attitude-designer` or
`.venv\Scripts\python.exe -m stk_attitude_designer.main`. Record an actual result
for every row; leave no item implicitly passing.

## Physical-display checklist

| ID | Exact manual action | Expected result | PASS / FAIL | Notes / evidence |
| --- | --- | --- | --- | --- |
| A | Launch the application from a terminal and wait for the initial calculation. | Main window opens without an exception; result becomes CURRENT; terminal/log contains no unhandled traceback. | | |
| B | Set the desktop/window area to **1366×768**, maximize the application, and visit Basic, Advanced, Plots, Ground Map and Mission 3D. | Primary controls remain reachable; no overlap, clipped action buttons, unusable splitter, or horizontal page loss. Scrolling is available where designed. | | |
| C | If available, repeat B at **1920×1080**. | Layout uses the additional area without oversized blank regions or detached/overlapping controls. Mark N/A with reason if unavailable. | | |
| D | Load the example mission or configure SSO 561 km, rectangular 1.5°×0.5° sensor, FMC OFF; open **Ground Map**. | Offline coastlines, past/future ground track, satellite/subpoint marker, boresight intercept and footprint render without a network connection. | | |
| E | Configure duration **6000 s**, calculation step **10 s**, SSO 561 km and FMC OFF; recalculate and inspect every ±180° crossing on Ground Map. | Track and footprint split at the antimeridian; no false horizontal line crosses the map interior. | | |
| F | Restore the normal validation mission, open **Mission 3D**, and select Earth Overview. | Native 3D scene renders Earth, orbit and spacecraft without black/blank output or backend error. | | |
| G | Inspect Earth from an oblique camera angle and near the limb. | Earth is visibly oblate, with coherent latitude/longitude grid, equator and coastline drape; it is not rendered as an arbitrary sphere. | | |
| H | Toggle the orbit layer off and on, then orbit the camera around Earth. | ECEF orbit polyline is continuous and correctly surrounds Earth; toggling changes visibility only and does not recalculate. | | |
| I | Play at 1× and observe the spacecraft for at least 30 s of mission time. | Satellite position and attitude advance smoothly along the orbit and remain synchronized with MET and plots. | | |
| J | Select a **rectangular** sensor and scrub through nadir and FMC portions. | Four-sided frustum follows the satellite attitude; surface footprint aligns with its projected rays; misses are shown with the documented amber/truncated behavior. | | |
| K | Select a **conical** sensor, recalculate, and repeat J. | Circular/conical frustum and footprint render without stale rectangular geometry or mesh artifacts. | | |
| L | Stop at three recorded times and compare the 2D footprint center/shape with the 3D surface footprint at the same cursor time. | Both views represent the same published MissionSolution sample; position, pass side and footprint orientation agree qualitatively. | | |
| M | Press Play, Pause, Play, then Pause using toolbar controls and Spacebar if supported. | Playback starts/stops immediately without cursor jumps, duplicate timers or scientific recalculation. | | |
| N | Drag the timeline repeatedly to start, ramp, settled FMC, exit ramp and final sample. | Map, 3D pose/frustum, plots, timeline marker and telemetry update to one shared time with no visible desynchronization. | | |
| O | Run playback at **0.25×**, **1×** and **4×** for at least 15 s each. | Cursor rate changes accordingly; rendering remains responsive and reaches valid samples without accumulating lag. | | |
| P | Select **Follow Satellite**, play and scrub. | Camera follows the spacecraft without changing mission results or losing the satellite. | | |
| Q | Select **Earth Overview** after P. | Camera returns to a stable whole-Earth view; mission cursor and solution remain unchanged. | | |
| R | Toggle Earth grid, coastlines, orbit, footprint/frustum and optional axes repeatedly. | Each layer changes visibility independently; no solve starts and no stale state is introduced. | | |
| S | Edit an Orbit/Sensor/FMC value in Advanced, switch to Basic, then return to Advanced. | Basic summary and Advanced controls show the same project value/result; switching modes neither loses edits nor creates a second model. | | |
| T | From CURRENT, edit a physical parameter and observe the interval before calculation completes. | State becomes STALE/CALCULATING, prior results are visibly outdated/dimmed, and every export action is disabled. | | |
| U | Allow automatic recalculation or press Recalculate. | Only the newest revision becomes CURRENT; views refresh together and export is re-enabled only for a valid result. | | |
| V | Record application memory, then run at least **10 min** of repeated 4× playback, scrubbing, camera changes and layer toggles; record final memory and responsiveness. | No crash, steadily degrading frame rate, duplicated actors, obvious unbounded memory growth, or unreleased native window/resource is observed. | | |

## Gate decision

| Decision | Selection / notes |
| --- | --- |
| All applicable A–V PASS | ☐ |
| One or more FAIL | ☐ |
| Retest required | ☐ |
| Tester sign-off | |

This gate remains **PENDING** until a tester supplies the completed table and
evidence. Do not infer PASS from automated GUI tests.
